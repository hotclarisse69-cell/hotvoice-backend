"""
Notification service — simulated by default, pluggable to Twilio/SMTP/Expo.
Every attempt is logged to NotificationLog.
"""
import logging
import smtplib
from email.mime.text import MIMEText
from typing import Optional
import httpx
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.models import NotificationLog

logger = logging.getLogger(__name__)


def _log(db: Session, user_id: int, alert_id: Optional[int],
         channel: str, recipient: str, message: str, status: str):
    log = NotificationLog(
        user_id=user_id, alert_id=alert_id,
        channel=channel, recipient=recipient,
        message=message, status=status
    )
    db.add(log)
    db.commit()


def send_sms(db: Session, user_id: int, alert_id: Optional[int],
             to_phone: str, message: str):
    if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
        try:
            from twilio.rest import Client
            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            client.messages.create(body=message, from_=settings.TWILIO_FROM_NUMBER, to=to_phone)
            _log(db, user_id, alert_id, "sms", to_phone, message, "sent")
            logger.info(f"SMS envoyé à {to_phone}")
        except Exception as e:
            _log(db, user_id, alert_id, "sms", to_phone, message, "failed")
            logger.error(f"SMS échoué : {e}")
    else:
        # Simulated — log only
        _log(db, user_id, alert_id, "sms", to_phone, message, "simulated")
        logger.info(f"[SIM SMS→{to_phone}] {message}")


def send_email(db: Session, user_id: int, alert_id: Optional[int],
               to_email: str, subject: str, body: str):
    if settings.SMTP_USER and settings.SMTP_PASSWORD:
        try:
            msg = MIMEText(body, "html", "utf-8")
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_USER
            msg["To"] = to_email
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as s:
                s.starttls()
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.sendmail(settings.SMTP_USER, to_email, msg.as_string())
            _log(db, user_id, alert_id, "email", to_email, body, "sent")
        except Exception as e:
            _log(db, user_id, alert_id, "email", to_email, body, "failed")
            logger.error(f"Email échoué : {e}")
    else:
        _log(db, user_id, alert_id, "email", to_email, body, "simulated")
        logger.info(f"[SIM EMAIL→{to_email}] {subject}")


def send_push(db: Session, user_id: int, alert_id: Optional[int],
              push_token: str, title: str, body: str):
    try:
        payload = {"to": push_token, "title": title, "body": body, "sound": "default"}
        r = httpx.post(settings.EXPO_PUSH_URL, json=payload, timeout=5)
        status = "sent" if r.status_code == 200 else "failed"
        _log(db, user_id, alert_id, "push", push_token, body, status)
    except Exception as e:
        _log(db, user_id, alert_id, "push", push_token, body, "failed")
        logger.error(f"Push échoué : {e}")


def notify_contacts_for_alert(db: Session, user, alert):
    """Notify all trusted contacts for a given alert."""
    lat = alert.latitude or "?"
    lon = alert.longitude or "?"
    maps_url = f"https://maps.google.com/?q={lat},{lon}" if alert.latitude else "Position inconnue"
    share_url = f"https://votre-domaine.com/api/alerts/public/{alert.share_token}" if alert.share_token else ""

    sms_body = (
        f"🚨 ALERTE HOTVOICE — {user.full_name} a déclenché une alerte !\n"
        f"Position : {maps_url}\n"
        f"Suivi en direct : {share_url}\n"
        f"Déclencheur : {alert.trigger_type}"
    )
    email_body = f"""
    <h2 style="color:red">🚨 Alerte de sécurité — HotVoice</h2>
    <p><b>{user.full_name}</b> a déclenché une alerte d'urgence.</p>
    <ul>
      <li><b>Déclencheur :</b> {alert.trigger_type} ({alert.trigger_keyword or '—'})</li>
      <li><b>Position GPS :</b> <a href="{maps_url}">{lat}, {lon}</a></li>
      <li><b>Heure :</b> {alert.created_at.strftime('%d/%m/%Y %H:%M:%S')} UTC</li>
    </ul>
    <p><a href="{share_url}">📍 Voir la position en temps réel</a></p>
    <p style="color:gray;font-size:12px">HotVoice — Protection des individus</p>
    """

    for contact in user.trusted_contacts:
        if not contact.notify_on_alert:
            continue
        send_sms(db, user.id, alert.id, contact.phone, sms_body)
        if contact.email:
            send_email(db, user.id, alert.id, contact.email,
                       f"🚨 Alerte de {user.full_name}", email_body)

    if user.push_token:
        send_push(db, user.id, alert.id, user.push_token,
                  "🚨 Alerte envoyée", f"Votre alerte a été transmise à vos contacts.")
