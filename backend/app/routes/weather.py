"""
WildEye Predictor — Weather API Routes
"""

from fastapi import APIRouter
from ..services.weather_service import get_simulated_weather

router = APIRouter(prefix="/api/weather", tags=["weather"])


@router.get("/{segment_id}")
def get_weather(segment_id: str):
    """Get current weather for a segment."""
    return get_simulated_weather(segment_id)


@router.get("")
def get_all_weather():
    """Get weather for all segments."""
    segment_ids = ["S1", "S2", "S3", "S4", "S5"]
    return {sid: get_simulated_weather(sid) for sid in segment_ids}
