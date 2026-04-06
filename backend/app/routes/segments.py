"""
WildEye Predictor — Segments API Routes
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..database import get_db, RoadSegment, Detection, RiskScore

router = APIRouter(prefix="/api/segments", tags=["segments"])


@router.get("")
def list_segments(db: Session = Depends(get_db)):
    """List all road segments with latest risk scores."""
    segments = db.query(RoadSegment).all()
    result = []
    for seg in segments:
        # Get latest risk score
        latest_risk = (
            db.query(RiskScore)
            .filter(RiskScore.segment_id == seg.id)
            .order_by(desc(RiskScore.timestamp))
            .first()
        )
        # Get recent detection count
        from datetime import datetime, timedelta
        cutoff = datetime.utcnow() - timedelta(minutes=30)
        det_count = (
            db.query(Detection)
            .filter(Detection.segment_id == seg.id, Detection.timestamp >= cutoff)
            .count()
        )

        result.append({
            "id": seg.id,
            "name": seg.name,
            "highway": seg.highway,
            "lat": seg.lat,
            "lon": seg.lon,
            "lat_end": seg.lat_end,
            "lon_end": seg.lon_end,
            "forest_distance": seg.forest_distance,
            "corridor_score": seg.corridor_score,
            "speed_limit": seg.speed_limit,
            "description": seg.description,
            "primary_species": seg.primary_species,
            "state": seg.state,
            "current_risk": {
                "value": latest_risk.risk_value if latest_risk else 0.2,
                "level": latest_risk.risk_level if latest_risk else "low",
            },
            "recent_detections_30min": det_count,
        })
    return result


@router.get("/{segment_id}")
def get_segment(segment_id: str, db: Session = Depends(get_db)):
    """Get segment detail with recent detections."""
    seg = db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
    if not seg:
        return {"error": "Segment not found"}

    from datetime import datetime, timedelta
    cutoff = datetime.utcnow() - timedelta(hours=1)
    recent_dets = (
        db.query(Detection)
        .filter(Detection.segment_id == segment_id, Detection.timestamp >= cutoff)
        .order_by(desc(Detection.timestamp))
        .limit(20)
        .all()
    )

    recent_risks = (
        db.query(RiskScore)
        .filter(RiskScore.segment_id == segment_id)
        .order_by(desc(RiskScore.timestamp))
        .limit(10)
        .all()
    )

    return {
        "id": seg.id,
        "name": seg.name,
        "highway": seg.highway,
        "lat": seg.lat,
        "lon": seg.lon,
        "lat_end": seg.lat_end,
        "lon_end": seg.lon_end,
        "forest_distance": seg.forest_distance,
        "corridor_score": seg.corridor_score,
        "speed_limit": seg.speed_limit,
        "description": seg.description,
        "primary_species": seg.primary_species,
        "state": seg.state,
        "recent_detections": [
            {
                "id": d.id,
                "species": d.species,
                "confidence": d.confidence,
                "timestamp": d.timestamp.isoformat(),
                "thermal_flag": d.thermal_flag,
                "source_camera": d.source_camera,
            }
            for d in recent_dets
        ],
        "risk_history": [
            {
                "value": r.risk_value,
                "level": r.risk_level,
                "timestamp": r.timestamp.isoformat(),
            }
            for r in recent_risks
        ],
    }
