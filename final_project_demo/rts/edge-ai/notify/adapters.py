"""
Notification Adapters
Send alerts via webhook, MQTT, or speaker
"""
import time
import json
import asyncio
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from enum import Enum
import httpx
from abc import ABC, abstractmethod


class EventType(str, Enum):
    """Event types for notifications"""
    UNKNOWN_ALERT = "unknown_alert"      # Fast path - unknown person detected
    KNOWN_PERSON = "known_person"        # Person recognized
    UNKNOWN_CONFIRMED = "unknown_confirmed"  # Unknown after full recognition
    SYSTEM_STATUS = "system_status"      # System health updates


@dataclass
class FaceEvent:
    """Face detection/recognition event"""
    event_type: EventType
    timestamp: float
    frame_id: int
    
    # Detection info
    bbox: Optional[tuple] = None
    detection_confidence: float = 0.0
    detection_time_ms: float = 0.0
    
    # Recognition info (for known persons)
    person_id: Optional[str] = None
    person_name: Optional[str] = None
    recognition_confidence: float = 0.0
    recognition_time_ms: float = 0.0
    
    # Total pipeline latency
    total_latency_ms: float = 0.0
    
    # Snapshot (base64 encoded image)
    snapshot: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "bbox": self.bbox,
            "detection_confidence": self.detection_confidence,
            "detection_time_ms": self.detection_time_ms,
            "person_id": self.person_id,
            "person_name": self.person_name,
            "recognition_confidence": self.recognition_confidence,
            "recognition_time_ms": self.recognition_time_ms,
            "total_latency_ms": self.total_latency_ms,
            "snapshot": self.snapshot
        }


class NotifyAdapter(ABC):
    """Base class for notification adapters"""
    
    @abstractmethod
    async def send(self, event: FaceEvent) -> bool:
        """Send notification"""
        pass
        
    @abstractmethod
    async def close(self):
        """Cleanup resources"""
        pass


class WebhookAdapter(NotifyAdapter):
    """Send events via HTTP webhook"""
    
    def __init__(
        self,
        url: str,
        timeout: float = 5.0,
        max_retries: int = 2
    ):
        self.url = url
        self.timeout = timeout
        self.max_retries = max_retries
        self.client = httpx.AsyncClient(timeout=timeout)
        
        # Stats
        self.sent_count = 0
        self.failed_count = 0
        
    async def send(self, event: FaceEvent) -> bool:
        """Send event to webhook endpoint"""
        for attempt in range(self.max_retries + 1):
            try:
                response = await self.client.post(
                    self.url,
                    json=event.to_dict(),
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code in (200, 201, 202):
                    self.sent_count += 1
                    return True
                else:
                    print(f"[Webhook] Error {response.status_code}: {response.text}")
                    
            except Exception as e:
                print(f"[Webhook] Request failed (attempt {attempt + 1}): {e}")
                
            if attempt < self.max_retries:
                await asyncio.sleep(0.1 * (attempt + 1))
                
        self.failed_count += 1
        return False
        
    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()
        
    def get_stats(self) -> Dict[str, int]:
        """Get adapter stats"""
        return {
            "sent": self.sent_count,
            "failed": self.failed_count
        }


class SpeakerAdapter(NotifyAdapter):
    """Play audio alerts via system speaker"""
    
    def __init__(self, enable: bool = False):
        self.enable = enable
        
    async def send(self, event: FaceEvent) -> bool:
        """Play audio alert for unknown persons"""
        if not self.enable:
            return True
            
        if event.event_type == EventType.UNKNOWN_ALERT:
            try:
                # macOS say command
                import subprocess
                subprocess.Popen(
                    ["say", "-v", "Samantha", "Alert! Unknown person detected"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                return True
            except Exception as e:
                print(f"[Speaker] Failed: {e}")
                return False
                
        elif event.event_type == EventType.KNOWN_PERSON and event.person_name:
            try:
                import subprocess
                subprocess.Popen(
                    ["say", "-v", "Samantha", f"Hello {event.person_name}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                return True
            except Exception as e:
                print(f"[Speaker] Failed: {e}")
                return False
                
        return True
        
    async def close(self):
        pass


class NotificationManager:
    """
    Manages multiple notification adapters.
    Ensures fast-path alerts are sent with highest priority.
    """
    
    def __init__(self):
        self.adapters: List[NotifyAdapter] = []
        self._queue: asyncio.Queue[FaceEvent] = asyncio.Queue()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        
    def add_adapter(self, adapter: NotifyAdapter):
        """Add a notification adapter"""
        self.adapters.append(adapter)
        
    async def start(self):
        """Start the notification worker"""
        self._running = True
        self._task = asyncio.create_task(self._worker())
        print(f"[NotificationManager] Started with {len(self.adapters)} adapters")
        
    async def stop(self):
        """Stop the notification worker"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
                
        for adapter in self.adapters:
            await adapter.close()
            
        print("[NotificationManager] Stopped")
        
    async def notify(self, event: FaceEvent):
        """
        Queue an event for notification.
        High priority events (UNKNOWN_ALERT) are sent immediately.
        """
        if event.event_type == EventType.UNKNOWN_ALERT:
            # Send immediately for fast-path
            await self._send_all(event)
        else:
            # Queue for background sending
            await self._queue.put(event)
            
    async def _worker(self):
        """Background worker for queued notifications"""
        while self._running:
            try:
                event = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=1.0
                )
                await self._send_all(event)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[NotificationManager] Worker error: {e}")
                
    async def _send_all(self, event: FaceEvent):
        """Send event to all adapters"""
        tasks = [adapter.send(event) for adapter in self.adapters]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
