"""
Stream Router - MJPEG streaming for live video
"""
import asyncio
import time
from typing import Optional
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import base64

router = APIRouter(prefix="/api/stream", tags=["stream"])

# Shared frame buffer - updated by Edge AI
_current_frame: Optional[bytes] = None
_frame_timestamp: float = 0
_frame_lock = asyncio.Lock()


async def update_frame(frame_base64: str):
    """Update current frame from Edge AI"""
    global _current_frame, _frame_timestamp
    async with _frame_lock:
        _current_frame = base64.b64decode(frame_base64)
        _frame_timestamp = time.time()


def get_current_frame() -> tuple[Optional[bytes], float]:
    """Get current frame and timestamp"""
    return _current_frame, _frame_timestamp


async def generate_mjpeg():
    """Generate MJPEG stream"""
    boundary = b"--frame\r\n"
    
    while True:
        frame, timestamp = get_current_frame()
        
        if frame:
            yield boundary
            yield b"Content-Type: image/jpeg\r\n\r\n"
            yield frame
            yield b"\r\n"
        
        # Target ~10 FPS
        await asyncio.sleep(0.1)


@router.get("/mjpeg")
async def mjpeg_stream():
    """
    MJPEG stream endpoint for live video.
    Open this URL in browser or use in <img> tag.
    """
    return StreamingResponse(
        generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@router.get("/snapshot")
async def get_snapshot():
    """Get latest snapshot as JPEG"""
    frame, timestamp = get_current_frame()
    
    if frame:
        return StreamingResponse(
            iter([frame]),
            media_type="image/jpeg",
            headers={
                "X-Timestamp": str(timestamp),
                "Cache-Control": "no-cache, no-store, must-revalidate"
            }
        )
    else:
        return {"error": "No frame available", "timestamp": 0}


@router.get("/status")
async def stream_status():
    """Get stream status"""
    frame, timestamp = get_current_frame()
    return {
        "has_frame": frame is not None,
        "last_frame_age": time.time() - timestamp if timestamp > 0 else -1,
        "last_timestamp": timestamp
    }
