from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.models import TrustedContact
from app.schemas.schemas import TrustedContactCreate, TrustedContactOut

router = APIRouter(prefix="/contacts", tags=["Trusted Contacts"])


@router.get("/", response_model=List[TrustedContactOut])
def list_contacts(user: User = Depends(get_current_user)):
    return user.trusted_contacts


@router.post("/", response_model=TrustedContactOut, status_code=201)
def add_contact(data: TrustedContactCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    contact = TrustedContact(owner_id=user.id, **data.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.put("/{contact_id}", response_model=TrustedContactOut)
def update_contact(contact_id: int, data: TrustedContactCreate,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = db.query(TrustedContact).filter(TrustedContact.id == contact_id,
                                        TrustedContact.owner_id == user.id).first()
    if not c:
        raise HTTPException(404, "Contact introuvable.")
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/{contact_id}", status_code=204)
def delete_contact(contact_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    c = db.query(TrustedContact).filter(TrustedContact.id == contact_id,
                                        TrustedContact.owner_id == user.id).first()
    if not c:
        raise HTTPException(404, "Contact introuvable.")
    db.delete(c)
    db.commit()
