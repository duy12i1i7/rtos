"""
Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class EventType(str, Enum):
    """Event types from Edge AI"""
    UNKNOWN_ALERT = "unknown_alert"
    KNOWN_PERSON = "known_person"
    UNKNOWN_CONFIRMED = "unknown_confirmed"
    SYSTEM_STATUS = "system_status"


# ============== Person Schemas ==============

class PersonCreate(BaseModel):
    """Create person request (used with file upload)"""
    name: str = Field(..., min_length=1, max_length=100)
    metadata: Optional[Dict[str, Any]] = None


class PersonUpdate(BaseModel):
    """Update person request"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    metadata: Optional[Dict[str, Any]] = None


class PersonResponse(BaseModel):
    """Person response"""
    id: str
    name: str
    created_at: float
    updated_at: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None
    has_embedding: bool = False


class PersonList(BaseModel):
    """List of persons"""
    persons: List[PersonResponse]
    total: int


# ============== Event Schemas ==============

class FaceEventCreate(BaseModel):
    """Event from Edge AI service"""
    event_type: EventType
    timestamp: float
    frame_id: int
    
    bbox: Optional[tuple] = None
    detection_confidence: float = 0.0
    detection_time_ms: float = 0.0
    
    person_id: Optional[str] = None
    person_name: Optional[str] = None
    recognition_confidence: float = 0.0
    recognition_time_ms: float = 0.0
    
    total_latency_ms: float = 0.0
    snapshot: Optional[str] = None


class EventResponse(BaseModel):
    """Event response"""
    id: int
    event_type: str
    timestamp: float
    person_id: Optional[str] = None
    person_name: Optional[str] = None
    detection_confidence: float = 0.0
    detection_time_ms: Optional[float] = None
    recognition_confidence: float = 0.0
    recognition_time_ms: Optional[float] = None
    total_latency_ms: float = 0.0
    snapshot: Optional[str] = None
    created_at: datetime


class EventList(BaseModel):
    """List of events"""
    events: List[EventResponse]
    total: int


# ============== Metrics Schemas ==============

class LatencyMetrics(BaseModel):
    """Latency statistics"""
    p50: float = 0.0
    p95: float = 0.0
    p99: float = 0.0
    min: float = 0.0
    max: float = 0.0
    avg: float = 0.0
    count: int = 0


class MetricsResponse(BaseModel):
    """Metrics response"""
    fps: float = 0.0
    uptime_seconds: float = 0.0
    detection_latency: LatencyMetrics
    recognition_latency: LatencyMetrics
    total_latency: LatencyMetrics
    counters: Dict[str, int] = {}
    
    
# ============== WebSocket Messages ==============

class WSMessage(BaseModel):
    """WebSocket message"""
    type: str
    data: Dict[str, Any]
