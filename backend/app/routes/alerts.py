"""
WildEye Predictor — Alerts API Routes
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
from ..database import get_db, Alert

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("")
def list_alerts(limit: int = 50, db: Session = Depends(get_db)):
    """List all alerts, most recent first."""
    alerts = (
        db.query(Alert)
        .order_by(desc(Alert.timestamp))
        .limit(limit)
        .all()
    )
    return [
        {
            "id": a.id,
            "segment_id": a.segment_id,
            "timestamp": a.timestamp.isoformat(),
            "alert_type": a.alert_type,
            "severity": a.severity,
            "status": a.status,
            "message": a.message,
            "acknowledged_by": a.acknowledged_by,
        }
        for a in alerts
    ]


@router.get("/active")
def active_alerts(db: Session = Depends(get_db)):
    """Get currently active alerts."""
    alerts = (
        db.query(Alert)
        .filter(Alert.status == "active")
        .order_by(desc(Alert.timestamp))
        .all()
    )
    return [
        {
            "id": a.id,
            "segment_id": a.segment_id,
            "timestamp": a.timestamp.isoformat(),
            "alert_type": a.alert_type,
            "severity": a.severity,
            "status": a.status,
            "message": a.message,
        }
        for a in alerts
    ]


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, ranger: str = "Ranger-1", db: Session = Depends(get_db)):
    """Acknowledge an alert."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        return {"error": "Alert not found"}

    alert.status = "acknowledged"
    alert.acknowledged_by = ranger
    alert.resolved_at = datetime.utcnow()
    db.commit()

    return {"status": "acknowledged", "alert_id": alert_id, "by": ranger}
