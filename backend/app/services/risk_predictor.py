"""
WildEye Predictor — Risk Prediction Service
XGBoost-based 30-minute collision risk prediction for road segments.
Uses weather, time, detection history, and corridor features.
"""

import os
import math
import random
import numpy as np
from datetime import datetime

# We'll use a heuristic model for MVP that mimics XGBoost behavior
# In production, this would load a trained model via joblib


class RiskPredictor:
    """Predicts 30-minute collision risk for a road segment."""

    def __init__(self):
        self.model_version = "heuristic-v1"
        self._base_risk = {
            "S1": 0.45,  # Bandipur - high corridor
            "S2": 0.35,  # Nagarhole
            "S3": 0.50,  # Mudumalai - very active
            "S4": 0.30,  # Anamalai
            "S5": 0.55,  # Kaziranga - critical
        }

    def _time_risk_factor(self, hour: int) -> float:
        """Animals are most active during crepuscular hours (dawn/dusk)."""
        # Peak risk: 5-7 AM (dawn) and 6-9 PM (dusk)
        if 5 <= hour <= 7:
            return 0.85
        elif 18 <= hour <= 21:
            return 0.95
        elif 22 <= hour or hour <= 4:
            return 0.70
        elif 8 <= hour <= 10:
            return 0.50
        else:
            return 0.25  # midday lowest

    def _weather_risk_factor(self, weather: dict) -> float:
        """Poor visibility and rain increase risk."""
        risk = 0.0
        vis = weather.get("visibility", 10)
        if vis < 1.0:
            risk += 0.4  # fog/heavy rain
        elif vis < 3.0:
            risk += 0.25
        elif vis < 5.0:
            risk += 0.1

        if weather.get("rainfall", 0) > 5:
            risk += 0.15
        elif weather.get("rainfall", 0) > 0:
            risk += 0.05

        if weather.get("is_night", 0):
            risk += 0.2

        return min(risk, 0.6)

    def _detection_risk_factor(self, recent_count_10min: int, recent_count_30min: int) -> float:
        """Recent detections significantly increase risk."""
        if recent_count_10min >= 3:
            return 0.9
        elif recent_count_10min >= 1:
            return 0.6
        elif recent_count_30min >= 3:
            return 0.4
        elif recent_count_30min >= 1:
            return 0.2
        return 0.0

    def _corridor_risk_factor(self, forest_distance: float, corridor_score: float) -> float:
        """Proximity to forest and corridor importance."""
        dist_factor = max(0, 1.0 - forest_distance * 5)  # closer = riskier
        return (dist_factor * 0.4 + corridor_score * 0.6)

    def _traffic_risk_factor(self, vehicle_count: int, avg_speed: float) -> float:
        """Higher speed + moderate traffic = higher collision risk."""
        speed_risk = min(avg_speed / 80.0, 1.0) * 0.5
        # Moderate traffic (not too low, not congested) is riskiest
        if 10 <= vehicle_count <= 40:
            traffic_risk = 0.4
        elif vehicle_count > 40:
            traffic_risk = 0.2  # congestion slows everyone
        else:
            traffic_risk = 0.1  # very low traffic
        return speed_risk + traffic_risk

    def _season_risk_factor(self, month: int) -> float:
        """Seasonal patterns in animal movement."""
        # Monsoon (Jun-Sep): animals cross roads more
        # Post-monsoon (Oct-Nov): high activity
        # Summer (Mar-May): water-seeking behavior
        seasonal = {
            1: 0.3, 2: 0.3, 3: 0.5, 4: 0.6, 5: 0.65,
            6: 0.7, 7: 0.75, 8: 0.7, 9: 0.65, 10: 0.6,
            11: 0.5, 12: 0.35
        }
        return seasonal.get(month, 0.4)

    def predict(
        self,
        segment_id: str,
        weather: dict,
        recent_detections_10min: int = 0,
        recent_detections_30min: int = 0,
        forest_distance: float = 0.1,
        corridor_score: float = 0.5,
        vehicle_count: int = 20,
        avg_speed: float = 45.0,
    ) -> dict:
        """
        Predict 30-minute collision risk for a segment.
        Returns risk_value (0-1) and risk_level.
        """
        now = datetime.now()
        hour = now.hour
        month = now.month

        # Calculate component risks
        base = self._base_risk.get(segment_id, 0.3)
        time_f = self._time_risk_factor(hour)
        weather_f = self._weather_risk_factor(weather)
        detection_f = self._detection_risk_factor(recent_detections_10min, recent_detections_30min)
        corridor_f = self._corridor_risk_factor(forest_distance, corridor_score)
        traffic_f = self._traffic_risk_factor(vehicle_count, avg_speed)
        season_f = self._season_risk_factor(month)

        # Weighted combination (mimicking XGBoost prediction)
        weights = {
            "base": 0.10,
            "time": 0.20,
            "weather": 0.15,
            "detection": 0.25,
            "corridor": 0.10,
            "traffic": 0.10,
            "season": 0.10,
        }

        risk_value = (
            weights["base"] * base +
            weights["time"] * time_f +
            weights["weather"] * weather_f +
            weights["detection"] * detection_f +
            weights["corridor"] * corridor_f +
            weights["traffic"] * traffic_f +
            weights["season"] * season_f
        )

        # Add small noise for realism
        risk_value = min(max(risk_value + random.uniform(-0.03, 0.03), 0.0), 1.0)
        risk_value = round(risk_value, 3)

        # Classify
        if risk_value >= 0.75:
            risk_level = "critical"
        elif risk_value >= 0.55:
            risk_level = "high"
        elif risk_value >= 0.35:
            risk_level = "moderate"
        else:
            risk_level = "low"

        features_used = {
            "hour": hour, "month": month,
            "time_factor": round(time_f, 3),
            "weather_factor": round(weather_f, 3),
            "detection_factor": round(detection_f, 3),
            "corridor_factor": round(corridor_f, 3),
            "traffic_factor": round(traffic_f, 3),
            "season_factor": round(season_f, 3),
        }

        return {
            "segment_id": segment_id,
            "timestamp": now.isoformat(),
            "risk_value": risk_value,
            "risk_level": risk_level,
            "model_version": self.model_version,
            "features_used": features_used,
            "prediction_window_minutes": 30,
        }


# Singleton instance
risk_predictor = RiskPredictor()
