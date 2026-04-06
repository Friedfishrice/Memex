"""
WildEye Predictor — Detection Simulator
Simulates YOLOv8 edge node detections with realistic timing and species distribution.
"""

import asyncio
import random
import json
import os
from datetime import datetime, timedelta
from typing import Callable, Optional

# Species configuration for Indian wildlife corridors
SPECIES_CONFIG = {
    "elephant": {
        "weight": 25, "confidence_range": (0.82, 0.97),
        "segments": ["S1", "S3", "S4", "S5"],
        "activity_hours": [(4, 8), (17, 22)],
        "thermal_boost": 0.08,
    },
    "deer": {
        "weight": 30, "confidence_range": (0.78, 0.95),
        "segments": ["S1", "S2", "S3", "S4", "S5"],
        "activity_hours": [(5, 9), (16, 21)],
        "thermal_boost": 0.06,
    },
    "wild_boar": {
        "weight": 15, "confidence_range": (0.75, 0.92),
        "segments": ["S1", "S3", "S4"],
        "activity_hours": [(18, 23), (3, 6)],
        "thermal_boost": 0.05,
    },
    "leopard": {
        "weight": 8, "confidence_range": (0.70, 0.90),
        "segments": ["S2"],
        "activity_hours": [(20, 4)],
        "thermal_boost": 0.10,
    },
    "cattle": {
        "weight": 12, "confidence_range": (0.88, 0.98),
        "segments": ["S2", "S4"],
        "activity_hours": [(6, 18)],
        "thermal_boost": 0.03,
    },
    "peacock": {
        "weight": 5, "confidence_range": (0.72, 0.88),
        "segments": ["S4"],
        "activity_hours": [(6, 10), (15, 18)],
        "thermal_boost": 0.04,
    },
    "gaur": {
        "weight": 8, "confidence_range": (0.80, 0.94),
        "segments": ["S3", "S4"],
        "activity_hours": [(5, 9), (16, 20)],
        "thermal_boost": 0.07,
    },
    "rhino": {
        "weight": 3, "confidence_range": (0.85, 0.96),
        "segments": ["S5"],
        "activity_hours": [(5, 8), (17, 21)],
        "thermal_boost": 0.09,
    },
}

# Segment GPS bounds for realistic detection coordinates
SEGMENT_BOUNDS = {
    "S1": {"lat": (11.6686, 11.6820), "lon": (76.6338, 76.6510)},
    "S2": {"lat": (12.0750, 12.0900), "lon": (76.1530, 76.1700)},
    "S3": {"lat": (11.5640, 11.5780), "lon": (76.5820, 76.5960)},
    "S4": {"lat": (10.5180, 10.5320), "lon": (76.9440, 76.9600)},
    "S5": {"lat": (26.5775, 26.5900), "lon": (93.1711, 93.1850)},
}


def _is_active_hour(hour: int, activity_hours: list) -> bool:
    """Check if current hour falls in species activity window."""
    for start, end in activity_hours:
        if start <= end:
            if start <= hour <= end:
                return True
        else:  # wraps midnight
            if hour >= start or hour <= end:
                return True
    return False


def _is_night(hour: int) -> bool:
    return hour < 6 or hour >= 19


def generate_detection(force_segment: Optional[str] = None) -> dict:
    """Generate a single simulated detection event."""
    now = datetime.now()
    hour = now.hour

    # Select species weighted by config + activity
    species_list = list(SPECIES_CONFIG.keys())
    weights = []
    for sp in species_list:
        cfg = SPECIES_CONFIG[sp]
        w = cfg["weight"]
        if _is_active_hour(hour, cfg["activity_hours"]):
            w *= 3  # much more likely during active hours
        weights.append(w)

    species = random.choices(species_list, weights=weights, k=1)[0]
    cfg = SPECIES_CONFIG[species]

    # Select segment
    if force_segment and force_segment in cfg["segments"]:
        segment_id = force_segment
    else:
        segment_id = random.choice(cfg["segments"])

    # Confidence with thermal boost at night
    conf_min, conf_max = cfg["confidence_range"]
    confidence = round(random.uniform(conf_min, conf_max), 3)
    thermal_flag = _is_night(hour)
    if thermal_flag:
        confidence = min(round(confidence + cfg["thermal_boost"], 3), 0.99)

    # GPS within segment bounds
    bounds = SEGMENT_BOUNDS[segment_id]
    lat = round(random.uniform(*bounds["lat"]), 6)
    lon = round(random.uniform(*bounds["lon"]), 6)

    # Bounding box (normalized 0-1)
    bbox_w = round(random.uniform(0.08, 0.25), 3)
    bbox_h = round(random.uniform(0.10, 0.30), 3)
    bbox_x = round(random.uniform(0.1, 0.9 - bbox_w), 3)
    bbox_y = round(random.uniform(0.2, 0.8 - bbox_h), 3)

    return {
        "segment_id": segment_id,
        "timestamp": now.isoformat(),
        "species": species,
        "confidence": confidence,
        "bbox": {"x": bbox_x, "y": bbox_y, "w": bbox_w, "h": bbox_h},
        "source_camera": "thermal" if thermal_flag else "rgb",
        "thermal_flag": thermal_flag,
        "lat": lat,
        "lon": lon,
        "model": "yolov8n",
    }


class DetectionSimulator:
    """Runs a background loop generating simulated detections."""

    def __init__(self, on_detection: Optional[Callable] = None):
        self.on_detection = on_detection
        self.running = False
        self._task = None
        self.detection_count = 0
        # Interval between detections (seconds): varies for realism
        self.min_interval = 3
        self.max_interval = 12

    async def start(self):
        """Start the detection simulation loop."""
        self.running = True
        self._task = asyncio.create_task(self._loop())
        print("[Simulator] Detection simulator started")

    async def stop(self):
        """Stop the simulation."""
        self.running = False
        if self._task:
            self._task.cancel()
        print("[Simulator] Detection simulator stopped")

    async def _loop(self):
        """Main simulation loop."""
        while self.running:
            try:
                # Generate detection
                detection = generate_detection()
                self.detection_count += 1
                detection["detection_id"] = self.detection_count

                # Callback
                if self.on_detection:
                    await self.on_detection(detection)

                # Variable wait for realism
                wait_time = random.uniform(self.min_interval, self.max_interval)
                # During peak hours, detections come faster
                hour = datetime.now().hour
                if 17 <= hour <= 21 or 5 <= hour <= 7:
                    wait_time *= 0.5
                elif 22 <= hour or hour <= 4:
                    wait_time *= 0.7

                await asyncio.sleep(wait_time)

            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Simulator] Error: {e}")
                await asyncio.sleep(5)


# Singleton
simulator = DetectionSimulator()
