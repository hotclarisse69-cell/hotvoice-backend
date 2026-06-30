from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.models import SafeZone
from app.schemas.schemas import SafeZoneCreate, SafeZoneOut, LocationCheck
from app.services.geofence import check_safe_zones, haversine_distance

router = APIRouter(prefix="/safezones", tags=["Safe Zones"])


@router.get("/", response_model=List[SafeZoneOut])
def list_zones(user: User = Depends(get_current_user)):
    return user.safe_zones


@router.post("/", response_model=SafeZoneOut, status_code=201)
def create_zone(data: SafeZoneCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    zone = SafeZone(user_id=user.id, **data.model_dump())
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone


@router.delete("/{zone_id}", status_code=204)
def delete_zone(zone_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    zone = db.query(SafeZone).filter(SafeZone.id == zone_id,
                                     SafeZone.user_id == user.id).first()
    if not zone:
        raise HTTPException(404, "Zone introuvable.")
    db.delete(zone)
    db.commit()


@router.post("/check")
def check_location(data: LocationCheck, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """Check if the given GPS position is within the user's safe zones."""
    all_safe, violated = check_safe_zones(data.latitude, data.longitude, user.safe_zones)
    return {
        "is_safe": all_safe,
        "violated_zones": [
            {
                "id": z.id,
                "name": z.name,
                "distance_meters": round(haversine_distance(data.latitude, data.longitude, z.latitude, z.longitude), 1)
            }
            for z in violated
        ]
    }
