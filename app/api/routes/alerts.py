import os
import uuid
import secrets
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from fastapi import WebSocket, WebSocketDisconnect

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.config import settings
from app.models.user import User
from app.models.models import Alert
from app.schemas.schemas import AlertOut, AlertCreate, AlertStatusUpdate, VoiceTriggerRequest, VoiceTriggerResponse
from app.services.notifications import notify_contacts_for_alert
from app.services.voice import detect_keyword
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/alerts", tags=["Alerts"])


def _generate_share_token():
    return secrets.token_urlsafe(32)


def _create_alert(db: Session, user: User, trigger_type: str,
                  keyword=None, lat=None, lon=None, address=None,
                  photo_path=None, audio_path=None, notes=None) -> Alert:
    alert = Alert(
        user_id=user.id,
        trigger_type=trigger_type,
        trigger_keyword=keyword,
        latitude=lat,
        longitude=lon,
        address=address,
        photo_path=photo_path,
        audio_path=audio_path,
        notes=notes,
        share_token=_generate_share_token(),
        status="active"
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


# ── Manual SOS (with optional photo) ─────────────────────────────────────────
@router.post("/sos", response_model=AlertOut, status_code=201)
async def trigger_sos(
    latitude: float = Form(None),
    longitude: float = Form(None),
    address: str = Form(None),
    notes: str = Form(None),
    photo: UploadFile = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    photo_path = None
    if photo:
        content = await photo.read()
        if len(content) > settings.MAX_PHOTO_SIZE_MB * 1024 * 1024:
            raise HTTPException(413, "Photo trop volumineuse.")
        fname = f"{uuid.uuid4().hex}.jpg"
        photo_path = os.path.join(settings.UPLOAD_DIR, "photos", fname)
        with open(photo_path, "wb") as f:
            f.write(content)

    alert = _create_alert(db, user, "manual", lat=latitude, lon=longitude,
                          address=address, photo_path=photo_path, notes=notes)
    notify_contacts_for_alert(db, user, alert)
    return alert


# ── Voice trigger ─────────────────────────────────────────────────────────────
@router.post("/voice-trigger", response_model=VoiceTriggerResponse)
def voice_trigger(data: VoiceTriggerRequest,
                  db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    keyword = detect_keyword(data.transcript)
    if not keyword:
        return VoiceTriggerResponse(
            triggered=False,
            keyword_detected=None,
            alert_id=None,
            message="Aucun mot-clé d'urgence détecté."
        )
    alert = _create_alert(db, user, "voice", keyword=keyword,
                          lat=data.latitude, lon=data.longitude, address=data.address)
    notify_contacts_for_alert(db, user, alert)
    return VoiceTriggerResponse(
        triggered=True,
        keyword_detected=keyword,
        alert_id=alert.id,
        message=f"Alerte déclenchée par le mot-clé : '{keyword}'"
    )


# ── Upload photo to existing alert ───────────────────────────────────────────
@router.post("/{alert_id}/photo", response_model=AlertOut)
async def upload_alert_photo(
    alert_id: int,
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == user.id).first()
    if not alert:
        raise HTTPException(404, "Alerte introuvable.")
    content = await photo.read()
    if len(content) > settings.MAX_PHOTO_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, "Photo trop volumineuse.")
    fname = f"{uuid.uuid4().hex}.jpg"
    path = os.path.join(settings.UPLOAD_DIR, "photos", fname)
    with open(path, "wb") as f:
        f.write(content)
    alert.photo_path = path
    db.commit()
    db.refresh(alert)

    # Broadcast update via WebSocket
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        loop.create_task(ws_manager.broadcast(alert_id, {"event": "photo_updated", "alert_id": alert_id}))
    except Exception:
        pass
    return alert


# ── List user's alerts ────────────────────────────────────────────────────────
@router.get("/", response_model=List[AlertOut])
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Alert).filter(Alert.user_id == user.id).order_by(Alert.created_at.desc()).all()


# ── Resolve / false alarm ─────────────────────────────────────────────────────
@router.patch("/{alert_id}/status", response_model=AlertOut)
def update_status(alert_id: int, data: AlertStatusUpdate,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if data.status not in ("resolved", "false_alarm"):
        raise HTTPException(400, "Statut invalide. Utilisez 'resolved' ou 'false_alarm'.")
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == user.id).first()
    if not alert:
        raise HTTPException(404, "Alerte introuvable.")
    alert.status = data.status
    alert.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(alert)
    return alert


# ── Public share link (no auth required) ─────────────────────────────────────
@router.get("/public/{share_token}")
def public_alert(share_token: str, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.share_token == share_token).first()
    if not alert:
        raise HTTPException(404, "Lien invalide ou expiré.")
    user = alert.user
    maps_url = None
    if alert.latitude and alert.longitude:
        maps_url = f"https://maps.google.com/?q={alert.latitude},{alert.longitude}"
    return {
        "person_name": user.full_name,
        "status": alert.status,
        "trigger_type": alert.trigger_type,
        "latitude": alert.latitude,
        "longitude": alert.longitude,
        "maps_url": maps_url,
        "created_at": alert.created_at,
        "blood_type": user.blood_type,
        "allergies": user.allergies,
    }


# ── WebSocket: real-time alert tracking ──────────────────────────────────────
@router.websocket("/ws/{alert_id}")
async def alert_ws(alert_id: int, websocket: WebSocket, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        await websocket.close(code=1008)
        return
    await ws_manager.connect(alert_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # Keep alive
    except WebSocketDisconnect:
        ws_manager.disconnect(alert_id, websocket)
