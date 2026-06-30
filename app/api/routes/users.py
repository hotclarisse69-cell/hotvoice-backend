from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.schemas import UserOut, PushTokenUpdate
from app.services.voice import extract_fingerprint_from_wav, fingerprint_to_json
from app.core.config import settings
import os, uuid

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def get_profile(user: User = Depends(get_current_user)):
    return user


@router.patch("/me/silent-mode")
def toggle_silent_mode(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.silent_mode = not user.silent_mode
    db.commit()
    return {"silent_mode": user.silent_mode}


@router.post("/me/push-token")
def update_push_token(data: PushTokenUpdate, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    user.push_token = data.push_token
    db.commit()
    return {"message": "Token enregistré."}


@router.post("/me/voice-enroll")
async def enroll_voice(
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """
    Enroll user's voice fingerprint.
    Send a WAV file (5-10 sec of the user speaking clearly).
    """
    content = await audio.read()
    if len(content) > settings.MAX_AUDIO_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, "Fichier audio trop volumineux.")

    fp = extract_fingerprint_from_wav(content)
    if fp is None:
        raise HTTPException(422, "Impossible d'extraire l'empreinte vocale. Envoyez un fichier WAV valide.")

    # Save audio file
    filename = f"{uuid.uuid4().hex}.wav"
    path = os.path.join(settings.UPLOAD_DIR, "audio", filename)
    with open(path, "wb") as f:
        f.write(content)

    user.voice_profile = fingerprint_to_json(fp)
    user.voice_enrolled_at = datetime.utcnow()
    db.commit()
    return {"message": "Empreinte vocale enregistrée avec succès.", "enrolled_at": user.voice_enrolled_at}


@router.post("/me/voice-verify")
async def verify_my_voice(
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Verify that audio matches the enrolled voice fingerprint."""
    if not user.voice_profile:
        raise HTTPException(400, "Aucune empreinte vocale enregistrée.")
    content = await audio.read()
    from app.services.voice import fingerprint_from_json, voices_match
    enrolled = fingerprint_from_json(user.voice_profile)
    candidate = extract_fingerprint_from_wav(content)
    if candidate is None:
        raise HTTPException(422, "Fichier WAV invalide.")
    match, similarity = voices_match(enrolled, candidate)
    return {"match": match, "similarity": round(similarity, 4), "threshold": settings.VOICE_SIMILARITY_THRESHOLD}


@router.get("/me/safety-card")
def get_safety_card(user: User = Depends(get_current_user)):
    """Public safety card data (shown to first responders)."""
    return {
        "full_name": user.full_name,
        "phone": user.phone,
        "blood_type": user.blood_type,
        "allergies": user.allergies,
        "medical_notes": user.medical_notes,
        "emergency_contacts": [
            {"name": c.name, "phone": c.phone, "relation": c.relationship_label}
            for c in user.trusted_contacts
        ]
    }
