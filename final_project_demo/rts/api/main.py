"""
Real-Time Face Recognition System - Backend API

FastAPI server providing:
- REST API for person enrollment and event management
- WebSocket for real-time event streaming
- MJPEG streaming for live video
- Metrics endpoint for dashboard
"""
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from routers import persons, events, ws, stream
from services.metrics import metrics_service
from routers.events import add_event_listener
from routers.stream import update_frame


class FrameUpdate(BaseModel):
    frame: str  # base64 encoded JPEG


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    print("[API] Starting up...")
    
    # Add metrics recording to event listener
    async def record_metrics(event: dict):
        metrics_service.record_event(event)
        
    add_event_listener(record_metrics)
    
    yield
    
    print("[API] Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="RTS Face Recognition API",
    description="Real-Time Face Recognition System Backend",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for web dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(persons.router)
app.include_router(events.router)
app.include_router(ws.router)
app.include_router(stream.router)

# Serve uploaded images
UPLOADS_DIR = "/app/uploads"
os.makedirs(UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.post("/api/frame")
async def receive_frame(data: FrameUpdate):
    """Receive frame from Edge AI for MJPEG streaming"""
    await update_frame(data.frame)
    return {"status": "ok"}


@app.get("/api/metrics")
async def get_metrics():
    """Get system metrics for dashboard"""
    return metrics_service.get_metrics()


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "RTS Face Recognition API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "persons": "/api/persons",
            "events": "/api/events",
            "metrics": "/api/metrics",
            "stream": "/api/stream/mjpeg",
            "websocket": "/ws/events"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )

