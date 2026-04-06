"""
WildEye Predictor — Main FastAPI Application
Edge-AI wildlife safety platform backend with real-time WebSocket broadcasting.
"""

import asyncio
import json
import os
from datetime import datetime
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db, SessionLocal, RoadSegment, Detection, RiskScore, Alert
from .routes import segments, detections, alerts, risk, weather
from .services.detection_simulator import simulator, generate_detection
from .services.risk_predictor import risk_predictor
from .services.weather_service import get_simulated_weather, get_weather_features
from .services.alert_engine import alert_engine


# ─── WebSocket Connection Manager ───────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"[WS] Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"[WS] Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """Broadcast JSON message to all connected clients."""
        dead = []
        for conn in self.active_connections:
            try:
                await conn.send_json(message)
            except Exception:
                dead.append(conn)
        for d in dead:
            self.disconnect(d)


manager = ConnectionManager()


# ─── Seed Database ──────────────────────────────────────────────────

def seed_database():
    """Load road segments from data file into DB."""
    db = SessionLocal()
    try:
        existing = db.query(RoadSegment).count()
        if existing > 0:
            print(f"[Seed] Database already has {existing} segments. Skipping.")
            return

        data_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "segments.json")
        if not os.path.exists(data_path):
            print(f"[Seed] segments.json not found at {data_path}")
            return

        with open(data_path, "r") as f:
            segments_data = json.load(f)

        for seg in segments_data:
            db_seg = RoadSegment(
                id=seg["id"],
                name=seg["name"],
                highway=seg["highway"],
                lat=seg["lat"],
                lon=seg["lon"],
                lat_end=seg["lat_end"],
                lon_end=seg["lon_end"],
                forest_distance=seg["forest_distance"],
                corridor_score=seg["corridor_score"],
                speed_limit=seg["speed_limit"],
                description=seg["description"],
                primary_species=seg["primary_species"],
                state=seg["state"],
            )
            db.add(db_seg)

        db.commit()
        print(f"[Seed] Loaded {len(segments_data)} road segments.")
    except Exception as e:
        print(f"[Seed] Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()


# ─── Detection Event Handler ────────────────────────────────────────

async def handle_detection(detection: dict):
    """Process a detection event: store in DB, check alerts, update risk, broadcast."""
    db = SessionLocal()
    try:
        # Store detection
        det = Detection(
            segment_id=detection["segment_id"],
            timestamp=datetime.fromisoformat(detection["timestamp"]),
            species=detection["species"],
            confidence=detection["confidence"],
            bbox_x=detection["bbox"]["x"],
            bbox_y=detection["bbox"]["y"],
            bbox_w=detection["bbox"]["w"],
            bbox_h=detection["bbox"]["h"],
            source_camera=detection["source_camera"],
            thermal_flag=detection["thermal_flag"],
            lat=detection["lat"],
            lon=detection["lon"],
        )
        db.add(det)
        db.commit()

        # Check for detection alert
        det_alert = alert_engine.check_detection_alert(detection)
        if det_alert:
            db_alert = Alert(
                segment_id=det_alert["segment_id"],
                alert_type=det_alert["alert_type"],
                severity=det_alert["severity"],
                status=det_alert["status"],
                message=det_alert["message"],
            )
            db.add(db_alert)
            db.commit()
            det_alert["id"] = db_alert.id

            # Broadcast alert
            await manager.broadcast({
                "type": "alert",
                "data": det_alert,
            })

        # Recalculate risk for this segment
        seg = db.query(RoadSegment).filter(RoadSegment.id == detection["segment_id"]).first()
        if seg:
            from datetime import timedelta
            now = datetime.utcnow()
            det_10 = db.query(Detection).filter(
                Detection.segment_id == seg.id,
                Detection.timestamp >= now - timedelta(minutes=10)
            ).count()
            det_30 = db.query(Detection).filter(
                Detection.segment_id == seg.id,
                Detection.timestamp >= now - timedelta(minutes=30)
            ).count()

            wx = get_simulated_weather(seg.id)
            wx_feat = get_weather_features(wx)

            risk_result = risk_predictor.predict(
                segment_id=seg.id,
                weather=wx_feat,
                recent_detections_10min=det_10,
                recent_detections_30min=det_30,
                forest_distance=seg.forest_distance,
                corridor_score=seg.corridor_score,
            )

            # Store risk score
            rs = RiskScore(
                segment_id=seg.id,
                risk_value=risk_result["risk_value"],
                risk_level=risk_result["risk_level"],
                model_version=risk_result["model_version"],
                features_used=risk_result["features_used"],
            )
            db.add(rs)
            db.commit()

            # Get LED sign state
            led_state = alert_engine.get_led_sign_state(
                risk_result["risk_value"],
                active_detection=True
            )

            # Broadcast risk update
            await manager.broadcast({
                "type": "risk_update",
                "data": {
                    **risk_result,
                    "segment_name": seg.name,
                    "led_sign": led_state,
                    "weather": wx,
                },
            })

            # Check risk alert
            risk_alert = alert_engine.check_risk_alert(risk_result)
            if risk_alert:
                db_alert2 = Alert(
                    segment_id=risk_alert["segment_id"],
                    alert_type=risk_alert["alert_type"],
                    severity=risk_alert["severity"],
                    status=risk_alert["status"],
                    message=risk_alert["message"],
                )
                db.add(db_alert2)
                db.commit()
                risk_alert["id"] = db_alert2.id

                await manager.broadcast({
                    "type": "alert",
                    "data": risk_alert,
                })

        # Broadcast detection
        await manager.broadcast({
            "type": "detection",
            "data": detection,
        })

    except Exception as e:
        print(f"[Handler] Error processing detection: {e}")
        db.rollback()
    finally:
        db.close()


# ─── Background Risk Update Task ────────────────────────────────────

async def periodic_risk_update():
    """Update risk scores for all segments every 30 seconds."""
    while True:
        try:
            await asyncio.sleep(30)
            db = SessionLocal()
            segs = db.query(RoadSegment).all()

            for seg in segs:
                from datetime import timedelta
                now = datetime.utcnow()
                det_10 = db.query(Detection).filter(
                    Detection.segment_id == seg.id,
                    Detection.timestamp >= now - timedelta(minutes=10)
                ).count()
                det_30 = db.query(Detection).filter(
                    Detection.segment_id == seg.id,
                    Detection.timestamp >= now - timedelta(minutes=30)
                ).count()

                wx = get_simulated_weather(seg.id)
                wx_feat = get_weather_features(wx)

                risk_result = risk_predictor.predict(
                    segment_id=seg.id,
                    weather=wx_feat,
                    recent_detections_10min=det_10,
                    recent_detections_30min=det_30,
                    forest_distance=seg.forest_distance,
                    corridor_score=seg.corridor_score,
                )

                rs = RiskScore(
                    segment_id=seg.id,
                    risk_value=risk_result["risk_value"],
                    risk_level=risk_result["risk_level"],
                    model_version=risk_result["model_version"],
                    features_used=risk_result["features_used"],
                )
                db.add(rs)

                led_state = alert_engine.get_led_sign_state(risk_result["risk_value"])

                await manager.broadcast({
                    "type": "risk_update",
                    "data": {
                        **risk_result,
                        "segment_name": seg.name,
                        "led_sign": led_state,
                        "weather": wx,
                    },
                })

            db.commit()
            db.close()

        except Exception as e:
            print(f"[RiskUpdate] Error: {e}")
            await asyncio.sleep(10)


# ─── App Lifespan ───────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB, seed data, start simulator on startup."""
    print("=" * 60)
    print("  🦁 WildEye Predictor — Starting up...")
    print("=" * 60)

    # Init database
    init_db()
    seed_database()

    # Start detection simulator
    simulator.on_detection = handle_detection
    await simulator.start()

    # Start periodic risk updates
    risk_task = asyncio.create_task(periodic_risk_update())

    print("[App] All systems online. Dashboard ready.")
    print("[App] WebSocket: ws://localhost:8000/ws")
    print("[App] API Docs: http://localhost:8000/docs")
    yield

    # Shutdown
    await simulator.stop()
    risk_task.cancel()
    print("[App] WildEye Predictor shut down.")


# ─── FastAPI App ─────────────────────────────────────────────────────

app = FastAPI(
    title="WildEye Predictor API",
    description="AI-driven roadside wildlife safety platform",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(segments.router)
app.include_router(detections.router)
app.include_router(alerts.router)
app.include_router(risk.router)
app.include_router(weather.router)


# ─── WebSocket Endpoint ─────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, listen for client messages
            data = await websocket.receive_text()
            # Client can send commands like trigger manual detection
            try:
                msg = json.loads(data)
                if msg.get("action") == "trigger_detection":
                    det = generate_detection(force_segment=msg.get("segment_id"))
                    await handle_detection(det)
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ─── Health Check ────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "name": "WildEye Predictor API",
        "version": "1.0.0",
        "status": "online",
        "modules": {
            "detection": "active",
            "prediction": "active",
            "alerting": "active",
        },
        "docs": "/docs",
        "websocket": "ws://localhost:8000/ws",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "simulator_running": simulator.running,
        "detection_count": simulator.detection_count,
        "alert_count": alert_engine.alert_count,
        "ws_connections": len(manager.active_connections),
    }
