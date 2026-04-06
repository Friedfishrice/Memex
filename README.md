# 🦁 WildEye Predictor

> **AI-driven roadside wildlife safety platform** — Real-time animal detection, predictive risk scoring, and automated highway alerting for forest-edge roads.

## Three-Layer Prevention System

| Layer | What it does | Technology |
|-------|-------------|-----------|
| 🔍 **Detection** | "Animal present now" — detects wildlife in real-time | YOLOv8n + RGB/Thermal fusion |
| 🧠 **Prediction** | "This road is risky in 30 min" — forecasts collision risk | XGBoost with weather/time/history |
| 🚨 **Intervention** | "Warn drivers immediately" — triggers highway alerts | LED signs + Dashboard + Notifications |

## Quick Start

### 1. Backend (FastAPI)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

### 3. Open Dashboard

- **Dashboard**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **WebSocket**: ws://localhost:8000/ws
- **Health**: http://localhost:8000/health

## Architecture

```
Edge Node (Simulated)         Backend (FastAPI)              Dashboard (Next.js)
┌──────────────────┐    ┌──────────────────────────┐    ┌─────────────────────┐
│ 📷 Video Stream  │    │ 🔌 REST API (FastAPI)    │    │ 🗺️ Leaflet Map      │
│ 🌡️ Thermal Sim   │───▶│ ⚡ WebSocket Broadcast   │◀──▶│ 📊 Risk Dashboard   │
│ 📍 GPS Coords    │    │ 🧠 XGBoost Predictor     │    │ 🔔 Alert Feed       │
│ 🤖 YOLOv8n      │    │ 💾 SQLite Database       │    │ 🚦 LED Sign Sim     │
└──────────────────┘    └──────────────────────────┘    └─────────────────────┘
```

## Road Segments Monitored

| ID | Location | Highway | Primary Species |
|----|----------|---------|----------------|
| S1 | Bandipur Elephant Corridor | NH-766 | 🐘 🦌 🐗 |
| S2 | Nagarhole Leopard Zone | NH-212 | 🐆 🦌 🐄 |
| S3 | Mudumalai Crossing Point | NH-181 | 🐘 🦬 🦌 |
| S4 | Anamalai-Pollachi Corridor | NH-67 | 🐘 🦬 🦚 |
| S5 | Kaziranga Highway Strip | NH-715 | 🦏 🐘 🦌 |

## Tech Stack

- **Backend**: Python, FastAPI, SQLAlchemy, XGBoost
- **Frontend**: Next.js 15, React, Leaflet, CSS
- **ML**: Heuristic risk model (mimicking XGBoost), YOLOv8n (simulated)
- **Real-time**: WebSocket, Connection Manager
- **Database**: SQLite (MVP) → PostgreSQL + PostGIS (production)

## Demo Flow

1. Map shows 5 road segments colored by risk (green/yellow/red)
2. Detection simulator generates animal sightings every 3-12 seconds
3. Risk scores update in real-time as detections accumulate
4. LED highway sign changes to "SLOW DOWN" on high-risk events
5. Alerts fire for priority species (elephant, leopard, rhino)
6. Analytics show species distribution and peak risk hours (6-9 PM)

## License

MIT — Built for wildlife conservation and road safety.
