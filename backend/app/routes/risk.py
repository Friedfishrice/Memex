"""
WildEye Predictor — Risk API Routes
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime, timedelta
from ..database import get_db, RoadSegment, Detection, RiskScore
from ..services.risk_predictor import risk_predictor
from ..services.weather_service import get_simulated_weather, get_weather_features

router = APIRouter(prefix="/api/risk", tags=["risk"])


@router.get("/current")
def current_risk(db: Session = Depends(get_db)):
    """Get current risk scores for all segments."""
    segments = db.query(RoadSegment).all()
    results = []

    for seg in segments:
        # Count recent detections
        now = datetime.utcnow()
        det_10min = (
            db.query(Detection)
            .filter(Detection.segment_id == seg.id, Detection.timestamp >= now - timedelta(minutes=10))
            .count()
        )
        det_30min = (
            db.query(Detection)
            .filter(Detection.segment_id == seg.id, Detection.timestamp >= now - timedelta(minutes=30))
            .count()
        )

        # Get weather
        weather = get_simulated_weather(seg.id)
        weather_features = get_weather_features(weather)

        # Predict
        prediction = risk_predictor.predict(
            segment_id=seg.id,
            weather=weather_features,
            recent_detections_10min=det_10min,
            recent_detections_30min=det_30min,
            forest_distance=seg.forest_distance,
            corridor_score=seg.corridor_score,
        )

        results.append({
            "segment_id": seg.id,
            "segment_name": seg.name,
            **prediction,
            "weather": weather,
        })

    return results


@router.get("/predict/{segment_id}")
def predict_segment(segment_id: str, db: Session = Depends(get_db)):
    """Predict 30-min risk for a specific segment."""
    seg = db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
    if not seg:
        return {"error": "Segment not found"}

    now = datetime.utcnow()
    det_10min = (
        db.query(Detection)
        .filter(Detection.segment_id == seg.id, Detection.timestamp >= now - timedelta(minutes=10))
        .count()
    )
    det_30min = (
        db.query(Detection)
        .filter(Detection.segment_id == seg.id, Detection.timestamp >= now - timedelta(minutes=30))
        .count()
    )

    weather = get_simulated_weather(seg.id)
    weather_features = get_weather_features(weather)

    prediction = risk_predictor.predict(
        segment_id=seg.id,
        weather=weather_features,
        recent_detections_10min=det_10min,
        recent_detections_30min=det_30min,
        forest_distance=seg.forest_distance,
        corridor_score=seg.corridor_score,
    )

    return {
        "segment": {"id": seg.id, "name": seg.name, "highway": seg.highway},
        **prediction,
        "weather": weather,
    }


@router.get("/heatmap")
def risk_heatmap(db: Session = Depends(get_db)):
    """GeoJSON data for risk heatmap overlay."""
    segments = db.query(RoadSegment).all()
    features = []

    for seg in segments:
        latest_risk = (
            db.query(RiskScore)
            .filter(RiskScore.segment_id == seg.id)
            .order_by(desc(RiskScore.timestamp))
            .first()
        )
        risk_val = latest_risk.risk_value if latest_risk else 0.2

        features.append({
            "type": "Feature",
            "properties": {
                "segment_id": seg.id,
                "name": seg.name,
                "risk_value": risk_val,
                "risk_level": latest_risk.risk_level if latest_risk else "low",
                "highway": seg.highway,
            },
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [seg.lon, seg.lat],
                    [seg.lon_end, seg.lat_end],
                ],
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }
