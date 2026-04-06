"""
WildEye Predictor — Weather Service
Simulates weather data for road segments. Can optionally use OpenWeatherMap API.
"""

import math
import random
from datetime import datetime


# Simulated weather patterns for Indian forest corridors
WEATHER_CONDITIONS = [
    {"condition": "clear", "rainfall": 0.0, "visibility": 10.0, "humidity": 55},
    {"condition": "partly_cloudy", "rainfall": 0.0, "visibility": 8.0, "humidity": 60},
    {"condition": "cloudy", "rainfall": 0.0, "visibility": 6.0, "humidity": 70},
    {"condition": "light_rain", "rainfall": 2.5, "visibility": 4.0, "humidity": 80},
    {"condition": "rain", "rainfall": 8.0, "visibility": 2.5, "humidity": 90},
    {"condition": "heavy_rain", "rainfall": 20.0, "visibility": 1.0, "humidity": 95},
    {"condition": "fog", "rainfall": 0.0, "visibility": 0.5, "humidity": 98},
    {"condition": "mist", "rainfall": 0.0, "visibility": 2.0, "humidity": 85},
]


def _get_light_level(hour: int) -> str:
    if 6 <= hour < 7:
        return "dawn"
    elif 7 <= hour < 17:
        return "daylight"
    elif 17 <= hour < 19:
        return "dusk"
    else:
        return "night"


def _get_temperature(hour: int, month: int) -> float:
    """Simulate realistic Indian temperature based on hour and season."""
    base_temps = {1: 18, 2: 20, 3: 25, 4: 30, 5: 33, 6: 28,
                  7: 26, 8: 25, 9: 26, 10: 25, 11: 22, 12: 19}
    base = base_temps.get(month, 25)
    # Diurnal cycle: coolest at 5 AM, warmest at 2 PM
    hour_offset = -5 * math.cos(math.pi * (hour - 5) / 12)
    return round(base + hour_offset + random.uniform(-1, 1), 1)


def get_simulated_weather(segment_id: str) -> dict:
    """Generate realistic simulated weather for a segment."""
    now = datetime.now()
    hour = now.hour
    month = now.month

    # Weight towards clear/cloudy during demo, but allow variety
    weights = [30, 20, 15, 10, 8, 3, 7, 7]
    condition_data = random.choices(WEATHER_CONDITIONS, weights=weights, k=1)[0]

    # Reduce visibility at night
    light_level = _get_light_level(hour)
    visibility = condition_data["visibility"]
    if light_level in ("night", "dusk", "dawn"):
        visibility *= 0.6

    temperature = _get_temperature(hour, month)
    wind_speed = round(random.uniform(2, 15), 1)

    return {
        "segment_id": segment_id,
        "timestamp": now.isoformat(),
        "temperature": temperature,
        "rainfall": condition_data["rainfall"],
        "humidity": condition_data["humidity"],
        "visibility": round(visibility, 1),
        "wind_speed": wind_speed,
        "light_level": light_level,
        "condition": condition_data["condition"],
    }


def get_weather_features(weather: dict) -> dict:
    """Extract ML-ready features from weather data."""
    hour = datetime.fromisoformat(weather["timestamp"]).hour
    return {
        "temperature": weather["temperature"],
        "rainfall": weather["rainfall"],
        "visibility": weather["visibility"],
        "humidity": weather["humidity"],
        "wind_speed": weather["wind_speed"],
        "is_night": 1 if weather["light_level"] in ("night", "dusk", "dawn") else 0,
        "is_rainy": 1 if weather["rainfall"] > 0 else 0,
        "is_foggy": 1 if weather["condition"] in ("fog", "mist") else 0,
    }
