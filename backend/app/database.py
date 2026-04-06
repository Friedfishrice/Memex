"""
WildEye Predictor — Database Models & Engine
SQLAlchemy ORM models for all detection, risk, and alert data.
"""

import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, Float, String, Boolean,
    DateTime, Text, JSON, ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.pool import StaticPool

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "..", "wildeye.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id = Column(String(10), primary_key=True)
    name = Column(String(200), nullable=False)
    highway = Column(String(50), nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    lat_end = Column(Float, nullable=False)
    lon_end = Column(Float, nullable=False)
    forest_distance = Column(Float, default=0.0)
    corridor_score = Column(Float, default=0.0)
    speed_limit = Column(Integer, default=60)
    description = Column(Text, default="")
    primary_species = Column(JSON, default=[])
    state = Column(String(100), default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    detections = relationship("Detection", back_populates="segment")
    risk_scores = relationship("RiskScore", back_populates="segment")
    alerts = relationship("Alert", back_populates="segment")
    environments = relationship("Environment", back_populates="segment")
    traffic_stats = relationship("TrafficStats", back_populates="segment")


class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    segment_id = Column(String(10), ForeignKey("road_segments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    species = Column(String(50), nullable=False)
    confidence = Column(Float, nullable=False)
    bbox_x = Column(Float, default=0)
    bbox_y = Column(Float, default=0)
    bbox_w = Column(Float, default=0)
    bbox_h = Column(Float, default=0)
    source_camera = Column(String(20), default="rgb")
    thermal_flag = Column(Boolean, default=False)
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)

    segment = relationship("RoadSegment", back_populates="detections")


class Environment(Base):
    __tablename__ = "environment"

    id = Column(Integer, primary_key=True, autoincrement=True)
    segment_id = Column(String(10), ForeignKey("road_segments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    temperature = Column(Float, default=25.0)
    rainfall = Column(Float, default=0.0)
    humidity = Column(Float, default=60.0)
    visibility = Column(Float, default=10.0)
    wind_speed = Column(Float, default=5.0)
    light_level = Column(String(20), default="daylight")
    condition = Column(String(50), default="clear")

    segment = relationship("RoadSegment", back_populates="environments")


class TrafficStats(Base):
    __tablename__ = "traffic_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    segment_id = Column(String(10), ForeignKey("road_segments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    vehicle_count = Column(Integer, default=0)
    avg_speed = Column(Float, default=40.0)

    segment = relationship("RoadSegment", back_populates="traffic_stats")


class RiskScore(Base):
    __tablename__ = "risk_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    segment_id = Column(String(10), ForeignKey("road_segments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    risk_value = Column(Float, nullable=False)
    risk_level = Column(String(20), nullable=False)
    model_version = Column(String(20), default="xgb-v1")
    features_used = Column(JSON, default={})

    segment = relationship("RoadSegment", back_populates="risk_scores")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    segment_id = Column(String(10), ForeignKey("road_segments.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    alert_type = Column(String(30), nullable=False)  # detection, prediction, manual
    severity = Column(String(20), default="moderate")  # low, moderate, high, critical
    status = Column(String(20), default="active")  # active, acknowledged, resolved
    message = Column(Text, default="")
    acknowledged_by = Column(String(100), nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    segment = relationship("RoadSegment", back_populates="alerts")


def init_db():
    """Create all tables."""
    Base.metadata.create_all(bind=engine)
    print("[DB] Database initialized successfully.")


def drop_db():
    """Drop all tables."""
    Base.metadata.drop_all(bind=engine)
    print("[DB] Database dropped.")
