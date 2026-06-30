from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Float, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base


class TrustedContact(Base):
    __tablename__ = "trusted_contacts"
    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(120), nullable=False)
    phone = Column(String(20), nullable=False)
    email = Column(String(120), nullable=True)
    relationship_label = Column(String(60), nullable=True)  # "Mère", "Ami", etc.
    notify_on_alert = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    owner = relationship("User", back_populates="trusted_contacts")


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    trigger_type = Column(String(20), nullable=False)  # "voice"|"manual"|"checkin"|"geofence"
    trigger_keyword = Column(String(60), nullable=True)
    status = Column(String(20), default="active")  # active|resolved|false_alarm
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    address = Column(Text, nullable=True)
    photo_path = Column(String(255), nullable=True)
    audio_path = Column(String(255), nullable=True)
    share_token = Column(String(64), nullable=True, unique=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    user = relationship("User", back_populates="alerts")


class SafeZone(Base):
    __tablename__ = "safe_zones"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(120), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius_meters = Column(Float, default=200.0)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="safe_zones")


class CheckIn(Base):
    __tablename__ = "checkins"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    interval_minutes = Column(Integer, default=30)
    last_checkin_at = Column(DateTime, default=datetime.utcnow)
    next_due_at = Column(DateTime, nullable=False)
    active = Column(Boolean, default=True)
    alerted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="checkins")


class NotificationLog(Base):
    __tablename__ = "notification_logs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=True)
    channel = Column(String(20), nullable=False)  # sms|email|push
    recipient = Column(String(120), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(20), default="sent")  # sent|failed|simulated
    sent_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="notifications")


class ScamReport(Base):
    __tablename__ = "scam_reports"
    id = Column(Integer, primary_key=True, index=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    caller_phone = Column(String(20), nullable=True)
    voice_fingerprint = Column(Text, nullable=True)   # JSON array (numpy vector)
    photo_path = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    scam_type = Column(String(60), nullable=True)     # "arnaque financière", "usurpation", etc.
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    confirmed_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
