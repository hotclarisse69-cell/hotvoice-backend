from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.models import NotificationLog
from app.schemas.schemas import NotificationLogOut

router = APIRouter(prefix="/utils", tags=["Utilities"])


@router.post("/fake-call")
def trigger_fake_call(contact_name: str = "Maman", user: User = Depends(get_current_user)):
    """
    Returns the payload the mobile app uses to simulate an incoming call UI.
    The frontend (React Native) displays a full-screen fake call screen to help
    the user escape a dangerous situation discreetly.
    """
    return {
        "action": "fake_call",
        "caller_name": contact_name,
        "caller_number": "+237 6XX XXX XXX",
        "duration_seconds": 30,
        "instruction": "Afficher l'écran d'appel entrant simulé sur le téléphone."
    }


@router.get("/notifications", response_model=List[NotificationLogOut])
def list_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Full notification history for the current user."""
    return db.query(NotificationLog).filter(
        NotificationLog.user_id == user.id
    ).order_by(NotificationLog.sent_at.desc()).limit(100).all()
