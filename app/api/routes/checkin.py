from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.models import CheckIn
from app.schemas.schemas import CheckInCreate, CheckInOut

router = APIRouter(prefix="/checkin", tags=["Dead Man's Switch"])


@router.post("/start", response_model=CheckInOut, status_code=201)
def start_checkin(data: CheckInCreate, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    # Deactivate existing check-ins
    db.query(CheckIn).filter(CheckIn.user_id == user.id, CheckIn.active == True).update({"active": False})
    now = datetime.utcnow()
    ci = CheckIn(
        user_id=user.id,
        interval_minutes=data.interval_minutes,
        last_checkin_at=now,
        next_due_at=now + timedelta(minutes=data.interval_minutes)
    )
    db.add(ci)
    db.commit()
    db.refresh(ci)
    return ci


@router.post("/ping", response_model=CheckInOut)
def ping_checkin(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """User confirms they're safe — reset the timer."""
    ci = db.query(CheckIn).filter(CheckIn.user_id == user.id, CheckIn.active == True).first()
    if not ci:
        raise HTTPException(404, "Aucun check-in actif.")
    now = datetime.utcnow()
    ci.last_checkin_at = now
    ci.next_due_at = now + timedelta(minutes=ci.interval_minutes)
    ci.alerted = False
    db.commit()
    db.refresh(ci)
    return ci


@router.post("/stop", status_code=204)
def stop_checkin(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(CheckIn).filter(CheckIn.user_id == user.id, CheckIn.active == True).update({"active": False})
    db.commit()


@router.get("/status", response_model=List[CheckInOut])
def checkin_status(user: User = Depends(get_current_user)):
    return [ci for ci in user.checkins if ci.active]
