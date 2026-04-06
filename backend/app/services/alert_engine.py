"""
WildEye Predictor — Alert Engine
Threshold-based alert generation with deduplication and cooldown.
"""

from datetime import datetime, timedelta
from typing import Optional


class AlertEngine:
    """Generates and manages alerts based on detections and risk scores."""

    def __init__(self):
        # Cooldown: don't send same alert type for same segment within X seconds
        self._cooldowns = {}
        self.cooldown_seconds = 30
        self.alert_count = 0

        # Thresholds
        self.detection_confidence_threshold = 0.80
        self.risk_critical_threshold = 0.75
        self.risk_high_threshold = 0.55

        # High-priority species get immediate alerts
        self.priority_species = {"elephant", "leopard", "rhino", "gaur"}

    def _check_cooldown(self, key: str) -> bool:
        """Return True if we should suppress this alert (in cooldown)."""
        if key in self._cooldowns:
            elapsed = (datetime.now() - self._cooldowns[key]).total_seconds()
            if elapsed < self.cooldown_seconds:
                return True
        return False

    def _set_cooldown(self, key: str):
        self._cooldowns[key] = datetime.now()

    def check_detection_alert(self, detection: dict) -> Optional[dict]:
        """Check if a detection should trigger an alert."""
        segment_id = detection["segment_id"]
        species = detection["species"]
        confidence = detection["confidence"]

        # Check cooldown
        cd_key = f"det_{segment_id}_{species}"
        if self._check_cooldown(cd_key):
            return None

        # Priority species always alert
        if species in self.priority_species and confidence >= 0.70:
            self._set_cooldown(cd_key)
            self.alert_count += 1
            return {
                "id": self.alert_count,
                "segment_id": segment_id,
                "timestamp": datetime.now().isoformat(),
                "alert_type": "detection",
                "severity": "critical" if confidence >= 0.90 else "high",
                "status": "active",
                "message": f"🚨 {species.upper()} detected on segment {segment_id} "
                          f"(confidence: {confidence:.0%}). Immediate caution advised!",
                "species": species,
                "confidence": confidence,
            }

        # Normal species at high confidence
        if confidence >= self.detection_confidence_threshold:
            self._set_cooldown(cd_key)
            self.alert_count += 1
            return {
                "id": self.alert_count,
                "segment_id": segment_id,
                "timestamp": datetime.now().isoformat(),
                "alert_type": "detection",
                "severity": "moderate",
                "status": "active",
                "message": f"⚠️ {species.title()} detected on segment {segment_id} "
                          f"(confidence: {confidence:.0%}). Reduce speed.",
                "species": species,
                "confidence": confidence,
            }

        return None

    def check_risk_alert(self, risk_result: dict) -> Optional[dict]:
        """Check if a risk prediction should trigger an alert."""
        segment_id = risk_result["segment_id"]
        risk_value = risk_result["risk_value"]
        risk_level = risk_result["risk_level"]

        cd_key = f"risk_{segment_id}"
        if self._check_cooldown(cd_key):
            return None

        if risk_value >= self.risk_critical_threshold:
            self._set_cooldown(cd_key)
            self.alert_count += 1
            return {
                "id": self.alert_count,
                "segment_id": segment_id,
                "timestamp": datetime.now().isoformat(),
                "alert_type": "prediction",
                "severity": "critical",
                "status": "active",
                "message": f"🔴 CRITICAL: Segment {segment_id} risk at {risk_value:.0%}. "
                          f"High probability of animal crossing in next 30 minutes!",
                "risk_value": risk_value,
                "risk_level": risk_level,
            }
        elif risk_value >= self.risk_high_threshold:
            self._set_cooldown(cd_key)
            self.alert_count += 1
            return {
                "id": self.alert_count,
                "segment_id": segment_id,
                "timestamp": datetime.now().isoformat(),
                "alert_type": "prediction",
                "severity": "high",
                "status": "active",
                "message": f"🟠 HIGH RISK: Segment {segment_id} at {risk_value:.0%}. "
                          f"Animal crossing likely in next 30 minutes.",
                "risk_value": risk_value,
                "risk_level": risk_level,
            }

        return None

    def get_led_sign_state(self, risk_value: float, active_detection: bool = False) -> dict:
        """Determine LED sign state based on current conditions."""
        if active_detection or risk_value >= 0.75:
            return {
                "state": "danger",
                "color": "red",
                "message": "⚠️ SLOW DOWN — Animal crossing detected ahead!",
                "blink": True,
            }
        elif risk_value >= 0.55:
            return {
                "state": "caution",
                "color": "yellow",
                "message": "⚠️ CAUTION — Animal crossing risk ahead. Reduce speed.",
                "blink": False,
            }
        elif risk_value >= 0.35:
            return {
                "state": "advisory",
                "color": "amber",
                "message": "Wildlife zone — Drive carefully.",
                "blink": False,
            }
        else:
            return {
                "state": "safe",
                "color": "green",
                "message": "Wildlife zone — Normal conditions.",
                "blink": False,
            }


# Singleton
alert_engine = AlertEngine()
