"""
WildEye Predictor — Detections API Routes
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from datetime import datetime, timedelta
from ..database import get_db, Detection

router = APIRouter(prefix="/api/detections", tags=["detections"])


@router.get("")
def list_detections(limit: int = 50, segment_id: str = None, db: Session = Depends(get_db)):
    """List recent detections with optional segment filter."""
    q = db.query(Detection).order_by(desc(Detection.timestamp))
    if segment_id:
        q = q.filter(Detection.segment_id == segment_id)
    dets = q.limit(limit).all()

    return [
        {
            "id": d.id,
            "segment_id": d.segment_id,
            "timestamp": d.timestamp.isoformat(),
            "species": d.species,
            "confidence": d.confidence,
            "bbox": {"x": d.bbox_x, "y": d.bbox_y, "w": d.bbox_w, "h": d.bbox_h},
            "source_camera": d.source_camera,
            "thermal_flag": d.thermal_flag,
            "lat": d.lat,
            "lon": d.lon,
        }
        for d in dets
    ]


@router.get("/stats")
def detection_stats(db: Session = Depends(get_db)):
    """Species-wise detection statistics."""
    cutoff_24h = datetime.utcnow() - timedelta(hours=24)

    # Total counts
    total = db.query(Detection).filter(Detection.timestamp >= cutoff_24h).count()

    # By species
    species_counts = (
        db.query(Detection.species, func.count(Detection.id))
        .filter(Detection.timestamp >= cutoff_24h)
        .group_by(Detection.species)
        .all()
    )

    # By segment
    segment_counts = (
        db.query(Detection.segment_id, func.count(Detection.id))
        .filter(Detection.timestamp >= cutoff_24h)
        .group_by(Detection.segment_id)
        .all()
    )

    # By hour
    hourly = (
        db.query(func.strftime('%H', Detection.timestamp).label('hour'), func.count(Detection.id))
        .filter(Detection.timestamp >= cutoff_24h)
        .group_by('hour')
        .all()
    )

    # Thermal vs RGB
    thermal_count = (
        db.query(Detection)
        .filter(Detection.timestamp >= cutoff_24h, Detection.thermal_flag == True)
        .count()
    )

    return {
        "total_24h": total,
        "by_species": {sp: cnt for sp, cnt in species_counts},
        "by_segment": {seg: cnt for seg, cnt in segment_counts},
        "by_hour": {h: cnt for h, cnt in hourly},
        "thermal_detections": thermal_count,
        "rgb_detections": total - thermal_count,
    }
