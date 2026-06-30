"""
APScheduler background jobs:
- Dead man's switch: alert if user misses a check-in
- Geofence: flag active alerts with zone violations
"""
import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.models import CheckIn, Alert

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


def check_dead_mans_switch():
    db: Session = SessionLocal()
    try:
        overdue = db.query(CheckIn).filter(
            CheckIn.active == True,
            CheckIn.alerted == False,
            CheckIn.next_due_at <= datetime.utcnow()
        ).all()

        for ci in overdue:
            user = ci.user
            logger.warning(f"Dead man's switch déclenché pour user {user.id} ({user.full_name})")

            alert = Alert(
                user_id=user.id,
                trigger_type="checkin",
                trigger_keyword="dead_mans_switch",
                status="active",
                notes=f"Check-in manqué. Intervalle : {ci.interval_minutes} min."
            )
            db.add(alert)
            ci.alerted = True
            db.commit()
            db.refresh(alert)

            from app.services.notifications import notify_contacts_for_alert
            notify_contacts_for_alert(db, user, alert)
    except Exception as e:
        logger.error(f"Erreur scheduler check-in : {e}")
    finally:
        db.close()


def start_scheduler():
    scheduler.add_job(check_dead_mans_switch, "interval", minutes=1, id="dead_mans_switch")
    scheduler.start()
    logger.info("Scheduler démarré.")


def stop_scheduler():
    scheduler.shutdown()
