from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional, List
from datetime import datetime


# ── Auth ──────────────────────────────────────────────────────────────────────
class UserRegister(BaseModel):
    full_name: str
    phone: str
    email: Optional[str] = None
    password: str
    blood_type: Optional[str] = None
    allergies: Optional[str] = None
    medical_notes: Optional[str] = None


class UserLogin(BaseModel):
    phone: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    full_name: str


class UserOut(BaseModel):
    id: int
    full_name: str
    phone: str
    email: Optional[str]
    blood_type: Optional[str]
    allergies: Optional[str]
    medical_notes: Optional[str]
    silent_mode: bool
    voice_enrolled_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# ── Trusted Contacts ──────────────────────────────────────────────────────────
class TrustedContactCreate(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    relationship_label: Optional[str] = None
    notify_on_alert: bool = True


class TrustedContactOut(TrustedContactCreate):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ── Alerts ────────────────────────────────────────────────────────────────────
class AlertCreate(BaseModel):
    trigger_type: str = "manual"
    trigger_keyword: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class AlertStatusUpdate(BaseModel):
    status: str  # resolved | false_alarm


class AlertOut(BaseModel):
    id: int
    trigger_type: str
    trigger_keyword: Optional[str]
    status: str
    latitude: Optional[float]
    longitude: Optional[float]
    address: Optional[str]
    photo_path: Optional[str]
    share_token: Optional[str]
    notes: Optional[str]
    created_at: datetime
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


# ── Voice trigger ─────────────────────────────────────────────────────────────
class VoiceTriggerRequest(BaseModel):
    transcript: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None


class VoiceTriggerResponse(BaseModel):
    triggered: bool
    keyword_detected: Optional[str]
    alert_id: Optional[int]
    message: str


# ── Safe Zones ────────────────────────────────────────────────────────────────
class SafeZoneCreate(BaseModel):
    name: str
    latitude: float
    longitude: float
    radius_meters: float = 200.0


class SafeZoneOut(SafeZoneCreate):
    id: int
    active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class LocationCheck(BaseModel):
    latitude: float
    longitude: float


# ── Check-In ──────────────────────────────────────────────────────────────────
class CheckInCreate(BaseModel):
    interval_minutes: int = 30


class CheckInOut(BaseModel):
    id: int
    interval_minutes: int
    last_checkin_at: datetime
    next_due_at: datetime
    active: bool

    class Config:
        from_attributes = True


# ── Scam Shield ───────────────────────────────────────────────────────────────
class ScamReportCreate(BaseModel):
    caller_phone: Optional[str] = None
    description: Optional[str] = None
    scam_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class ScamReportOut(BaseModel):
    id: int
    caller_phone: Optional[str]
    description: Optional[str]
    scam_type: Optional[str]
    confirmed_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class ScamVerifyResponse(BaseModel):
    is_known_scammer: bool
    confidence: float
    reports_count: int
    scam_type: Optional[str]
    message: str


# ── Push Token ────────────────────────────────────────────────────────────────
class PushTokenUpdate(BaseModel):
    push_token: str


# ── Notification Log ──────────────────────────────────────────────────────────
class NotificationLogOut(BaseModel):
    id: int
    channel: str
    recipient: str
    message: str
    status: str
    sent_at: datetime

    class Config:
        from_attributes = True
