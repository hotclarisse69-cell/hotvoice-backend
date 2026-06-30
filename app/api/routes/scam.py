"""
Scam Shield — communautary voice fingerprint scam detection.
Users report scam calls → voice fingerprint stored → future callers compared.
"""
import os
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.config import settings
from app.models.user import User
from app.models.models import ScamReport
from app.schemas.schemas import ScamReportOut, ScamVerifyResponse
from app.services.voice import (
    extract_fingerprint_from_wav, fingerprint_to_json,
    fingerprint_from_json, cosine_similarity
)

router = APIRouter(prefix="/scam", tags=["Scam Shield"])


@router.post("/report", response_model=ScamReportOut, status_code=201)
async def report_scammer(
    caller_phone: str = Form(None),
    description: str = Form(None),
    scam_type: str = Form(None),
    latitude: float = Form(None),
    longitude: float = Form(None),
    voice_audio: UploadFile = File(None),  # WAV recording of scammer's voice
    photo: UploadFile = File(None),         # Screenshot / photo proof
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    voice_fp_json = None
    photo_path = None

    if voice_audio:
        content = await voice_audio.read()
        fp = extract_fingerprint_from_wav(content)
        if fp is not None:
            voice_fp_json = fingerprint_to_json(fp)
            # Save audio
            fname = f"scam_{uuid.uuid4().hex}.wav"
            with open(os.path.join(settings.UPLOAD_DIR, "audio", fname), "wb") as f:
                f.write(content)

    if photo:
        content = await photo.read()
        fname = f"scam_{uuid.uuid4().hex}.jpg"
        photo_path = os.path.join(settings.UPLOAD_DIR, "photos", fname)
        with open(photo_path, "wb") as f:
            f.write(content)

    # Check if same phone number already reported — increment counter
    existing = None
    if caller_phone:
        existing = db.query(ScamReport).filter(ScamReport.caller_phone == caller_phone).first()

    if existing:
        existing.confirmed_count += 1
        if voice_fp_json and not existing.voice_fingerprint:
            existing.voice_fingerprint = voice_fp_json
        if photo_path and not existing.photo_path:
            existing.photo_path = photo_path
        db.commit()
        db.refresh(existing)
        return existing

    report = ScamReport(
        reporter_id=user.id,
        caller_phone=caller_phone,
        voice_fingerprint=voice_fp_json,
        photo_path=photo_path,
        description=description,
        scam_type=scam_type,
        latitude=latitude,
        longitude=longitude,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.post("/verify-voice", response_model=ScamVerifyResponse)
async def verify_caller_voice(
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """
    Compare an audio recording of a caller against the scam database.
    Returns whether the voice matches a known scammer.
    """
    content = await audio.read()
    fp = extract_fingerprint_from_wav(content)
    if fp is None:
        raise HTTPException(422, "Fichier WAV invalide.")

    reports = db.query(ScamReport).filter(ScamReport.voice_fingerprint != None).all()
    best_sim = 0.0
    best_report = None

    for report in reports:
        try:
            stored_fp = fingerprint_from_json(report.voice_fingerprint)
            sim = cosine_similarity(fp, stored_fp)
            if sim > best_sim:
                best_sim = sim
                best_report = report
        except Exception:
            continue

    threshold = settings.VOICE_SIMILARITY_THRESHOLD
    is_scammer = best_sim >= threshold and best_report is not None and \
                 best_report.confirmed_count >= settings.SCAM_MIN_REPORTS

    if is_scammer and best_report:
        return ScamVerifyResponse(
            is_known_scammer=True,
            confidence=round(best_sim, 4),
            reports_count=best_report.confirmed_count,
            scam_type=best_report.scam_type,
            message=f"⚠️ Cette voix a été signalée {best_report.confirmed_count} fois "
                    f"comme arnaqueur ({best_report.scam_type or 'type inconnu'})."
        )

    return ScamVerifyResponse(
        is_known_scammer=False,
        confidence=round(best_sim, 4),
        reports_count=0,
        scam_type=None,
        message="Aucune correspondance avec les arnaqueurs connus."
    )


@router.get("/verify-phone/{phone}", response_model=ScamVerifyResponse)
def verify_caller_phone(phone: str, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    """Quick check by phone number."""
    report = db.query(ScamReport).filter(ScamReport.caller_phone == phone).first()
    if report and report.confirmed_count >= settings.SCAM_MIN_REPORTS:
        return ScamVerifyResponse(
            is_known_scammer=True,
            confidence=1.0,
            reports_count=report.confirmed_count,
            scam_type=report.scam_type,
            message=f"⚠️ Ce numéro a été signalé {report.confirmed_count} fois."
        )
    return ScamVerifyResponse(
        is_known_scammer=False,
        confidence=0.0,
        reports_count=report.confirmed_count if report else 0,
        scam_type=None,
        message="Numéro non signalé dans notre base."
    )


@router.get("/reports", response_model=List[ScamReportOut])
def list_scam_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """List all community scam reports (anonymized)."""
    return db.query(ScamReport).order_by(ScamReport.confirmed_count.desc()).all()
