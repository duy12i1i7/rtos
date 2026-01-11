"""
Events Router - Handle events from Edge AI and expose event log
"""
import os
import time
from typing import Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
import json

from models.schemas import FaceEventCreate, EventResponse, EventList

router = APIRouter(prefix="/api/events", tags=["events"])

# SQLite database for event logging
DATABASE_URL = "sqlite:///./events.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class EventModel(Base):
    """Event database model"""
    __tablename__ = "events"
    
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), index=True)
    timestamp = Column(Float, index=True)
    frame_id = Column(Integer)
    
    bbox = Column(String(100))
    detection_confidence = Column(Float)
    detection_time_ms = Column(Float)
    
    person_id = Column(String(50), index=True, nullable=True)
    person_name = Column(String(100), nullable=True)
    recognition_confidence = Column(Float)
    recognition_time_ms = Column(Float)
    
    total_latency_ms = Column(Float)
    snapshot = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)


# Create tables
Base.metadata.create_all(bind=engine)

# Event broadcast for WebSocket
_event_listeners = []

def add_event_listener(callback):
    """Add a callback to be notified of new events"""
    _event_listeners.append(callback)
    
def remove_event_listener(callback):
    """Remove an event listener"""
    if callback in _event_listeners:
        _event_listeners.remove(callback)

async def broadcast_event(event: dict):
    """Broadcast event to all listeners"""
    for listener in _event_listeners:
        try:
            await listener(event)
        except Exception as e:
            print(f"[Events] Broadcast error: {e}")


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("")
async def create_event(event: FaceEventCreate):
    """
    Receive event from Edge AI service.
    Stores in database and broadcasts to WebSocket clients.
    """
    db = SessionLocal()
    
    try:
        # Create database record
        db_event = EventModel(
            event_type=event.event_type.value,
            timestamp=event.timestamp,
            frame_id=event.frame_id,
            bbox=str(event.bbox) if event.bbox else None,
            detection_confidence=event.detection_confidence,
            detection_time_ms=event.detection_time_ms,
            person_id=event.person_id,
            person_name=event.person_name,
            recognition_confidence=event.recognition_confidence,
            recognition_time_ms=event.recognition_time_ms,
            total_latency_ms=event.total_latency_ms,
            snapshot=event.snapshot
        )
        
        db.add(db_event)
        db.commit()
        db.refresh(db_event)
        
        # Broadcast to WebSocket clients and metrics
        event_dict = {
            "id": db_event.id,
            "event_type": event.event_type.value,
            "timestamp": event.timestamp,
            "person_id": event.person_id,
            "person_name": event.person_name,
            "detection_confidence": event.detection_confidence,
            "detection_time_ms": event.detection_time_ms,
            "recognition_confidence": event.recognition_confidence,
            "recognition_time_ms": event.recognition_time_ms,
            "total_latency_ms": event.total_latency_ms,
            "snapshot": event.snapshot
        }
        
        await broadcast_event(event_dict)
        
        return {"status": "created", "id": db_event.id}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save event: {str(e)}")
    finally:
        db.close()


@router.get("", response_model=EventList)
async def list_events(
    event_type: Optional[str] = Query(None),
    person_id: Optional[str] = Query(None),
    from_timestamp: Optional[float] = Query(None),
    to_timestamp: Optional[float] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    """
    Get event log with optional filters.
    """
    db = SessionLocal()
    
    try:
        query = db.query(EventModel)
        
        if event_type:
            query = query.filter(EventModel.event_type == event_type)
            
        if person_id:
            query = query.filter(EventModel.person_id == person_id)
            
        if from_timestamp:
            query = query.filter(EventModel.timestamp >= from_timestamp)
            
        if to_timestamp:
            query = query.filter(EventModel.timestamp <= to_timestamp)
            
        # Get total count
        total = query.count()
        
        # Get paginated results
        events = query.order_by(EventModel.timestamp.desc()).offset(offset).limit(limit).all()
        
        return EventList(
            events=[
                EventResponse(
                    id=e.id,
                    event_type=e.event_type,
                    timestamp=e.timestamp,
                    person_id=e.person_id,
                    person_name=e.person_name,
                    detection_confidence=e.detection_confidence,
                    detection_time_ms=e.detection_time_ms,
                    recognition_confidence=e.recognition_confidence,
                    recognition_time_ms=e.recognition_time_ms,
                    total_latency_ms=e.total_latency_ms,
                    snapshot=e.snapshot,
                    created_at=e.created_at
                )
                for e in events
            ],
            total=total
        )
        
    finally:
        db.close()


@router.get("/stats")
async def get_event_stats():
    """Get event statistics for dashboard"""
    db = SessionLocal()
    
    try:
        # Time range - last hour
        hour_ago = time.time() - 3600
        
        # Count by type
        total = db.query(EventModel).filter(EventModel.timestamp >= hour_ago).count()
        unknown_alerts = db.query(EventModel).filter(
            EventModel.timestamp >= hour_ago,
            EventModel.event_type == "unknown_alert"
        ).count()
        known_persons = db.query(EventModel).filter(
            EventModel.timestamp >= hour_ago,
            EventModel.event_type == "known_person"
        ).count()
        
        # Latency stats
        recent_events = db.query(EventModel).filter(
            EventModel.timestamp >= hour_ago,
            EventModel.total_latency_ms > 0
        ).all()
        
        latencies = [e.total_latency_ms for e in recent_events]
        
        if latencies:
            latencies.sort()
            n = len(latencies)
            p50 = latencies[int(n * 0.5)]
            p95 = latencies[int(n * 0.95)]
            p99 = latencies[int(n * 0.99)]
            avg = sum(latencies) / n
        else:
            p50 = p95 = p99 = avg = 0
            
        return {
            "time_range": "last_hour",
            "total_events": total,
            "unknown_alerts": unknown_alerts,
            "known_persons": known_persons,
            "latency": {
                "p50": round(p50, 2),
                "p95": round(p95, 2),
                "p99": round(p99, 2),
                "avg": round(avg, 2)
            }
        }
        
    finally:
        db.close()


@router.delete("")
async def clear_events(before_timestamp: Optional[float] = Query(None)):
    """Clear old events from database"""
    db = SessionLocal()
    
    try:
        if before_timestamp:
            deleted = db.query(EventModel).filter(
                EventModel.timestamp < before_timestamp
            ).delete()
        else:
            # Clear all events older than 24 hours
            day_ago = time.time() - 86400
            deleted = db.query(EventModel).filter(
                EventModel.timestamp < day_ago
            ).delete()
            
        db.commit()
        return {"status": "deleted", "count": deleted}
        
    finally:
        db.close()
