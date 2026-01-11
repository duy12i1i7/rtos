"""
Edge AI Service - Main Pipeline
Real-time face recognition with fast-path unknown alerts

Pipeline Flow:
1. RTSP Reader captures frames (T1)
2. Face Detector finds faces (T2)
3. Fast Path: Immediate UnknownAlert if any face detected (T4 - high priority)
4. Confirm Path: Recognition against gallery (T3)
5. Update alert: KnownPerson or ConfirmedUnknown (T4)
"""
import asyncio
import signal
import time
import base64
import cv2
from typing import Optional
import numpy as np
import httpx

from config import settings
from ingest.rtsp_reader import RTSPReader
from ingest.republisher import RTSPRepublisher
from vision.detector import FaceDetector
from vision.recognizer import FaceRecognizer
from store.gallery import GalleryStore
from notify.adapters import (
    EventType,
    FaceEvent,
    NotificationManager,
    WebhookAdapter,
    SpeakerAdapter
)
from metrics.collector import metrics


class EdgeAIPipeline:
    """
    Main pipeline for real-time face recognition.
    Implements dual-path strategy:
    - Fast path: Immediate alert on face detection
    - Confirm path: Recognition to identify known persons
    """
    
    def __init__(self):
        # Components
        self.reader: Optional[RTSPReader] = None
        self.detector: Optional[FaceDetector] = None
        self.recognizer: Optional[FaceRecognizer] = None
        self.gallery: Optional[GalleryStore] = None
        self.notifier: Optional[NotificationManager] = None
        self.republisher: Optional[RTSPRepublisher] = None
        
        # State
        self._running = False
        self._frame_skip_counter = 0
        
        # Track recent faces to avoid duplicate alerts
        self._recent_faces: dict = {}  # bbox -> last_seen_time
        self._face_cooldown = 2.0  # seconds before re-alerting same face
        
        # HTTP client for frame streaming
        self._http_client: Optional[httpx.AsyncClient] = None
        self._frame_url = "http://api:8000/api/frame"
        
    async def initialize(self):
        """Initialize all components"""
        print("=" * 50)
        print("Edge AI Service - Initializing")
        print("=" * 50)
        
        # Initialize gallery store
        print("\n[1/5] Connecting to Redis...")
        self.gallery = GalleryStore(
            host=settings.redis_host,
            port=settings.redis_port
        )
        if not self.gallery.connect():
            print("[!] Warning: Redis not available, gallery will be empty")
        else:
            self.gallery.load_gallery()
            
        # Initialize detector
        print(f"\n[2/5] Loading detector ({settings.detector_backend})...")
        self.detector = FaceDetector(
            detector_backend=settings.detector_backend,
            max_faces=settings.max_faces
        )
        
        # Initialize recognizer
        print(f"\n[3/5] Loading recognizer ({settings.recognition_model})...")
        self.recognizer = FaceRecognizer(
            model_name=settings.recognition_model,
            threshold=settings.recognition_threshold
        )
        
        # Initialize notification manager
        print("\n[4/5] Setting up notifications...")
        self.notifier = NotificationManager()
        
        if settings.webhook_url:
            self.notifier.add_adapter(WebhookAdapter(settings.webhook_url))
            print(f"  - Webhook: {settings.webhook_url}")
            
        if settings.enable_speaker:
            self.notifier.add_adapter(SpeakerAdapter(enable=True))
            print("  - Speaker: enabled")
            
        await self.notifier.start()
        
        # Initialize RTSP reader
        print(f"\n[5/5] Connecting to camera: {settings.rtsp_url}")
        self.reader = RTSPReader(
            rtsp_url=settings.rtsp_url,
            fps_limit=settings.fps_limit
        )
        self.reader.start()
        
        # Start RTSP republisher for web viewing
        print("\n[6/6] Starting stream republisher...")
        self.republisher = RTSPRepublisher(
            source_url=settings.rtsp_url,
            target_url="rtsp://mediamtx:8554/camera"
        )
        self.republisher.start()
        
        print("\n" + "=" * 50)
        print("Initialization complete - Starting pipeline")
        print("=" * 50 + "\n")
        
    async def shutdown(self):
        """Cleanup resources"""
        print("\n[Shutdown] Stopping pipeline...")
        self._running = False
        
        if self.reader:
            self.reader.stop()
        if self.republisher:
            self.republisher.stop()
        if self.notifier:
            await self.notifier.stop()
            
        print("[Shutdown] Complete")
        
    async def run(self):
        """Main processing loop"""
        self._running = True
        
        while self._running:
            try:
                await self._process_frame()
            except Exception as e:
                print(f"[Pipeline] Error: {e}")
                await asyncio.sleep(0.1)
                
    async def _process_frame(self):
        """Process a single frame through the pipeline"""
        # Get frame from reader
        frame_data = self.reader.get_frame(timeout=1.0)
        
        if frame_data is None:
            await asyncio.sleep(0.01)
            return
            
        frame = frame_data.image
        frame_id = frame_data.frame_id
        capture_time = frame_data.timestamp
        
        # Record frame for FPS metrics
        metrics.record_frame()
        
        # Send frame to API for live streaming (every 3rd frame to reduce load)
        if frame_id % 3 == 0:
            await self._send_frame_to_api(frame)
        
        # Skip frames if configured
        self._frame_skip_counter += 1
        if self._frame_skip_counter < settings.skip_frames:
            return
        self._frame_skip_counter = 0
        
        # Stage 1: Detect faces
        detect_start = time.time()
        faces = self.detector.detect(frame, frame_id)
        detect_time_ms = (time.time() - detect_start) * 1000
        
        metrics.record_detection(detect_time_ms, len(faces))
        
        if not faces:
            return
            
        # Stage 2: Fast path - immediate unknown alert
        # This ensures we meet the <200ms requirement
        for face in faces:
            bbox_key = self._get_bbox_key(face.bbox)
            
            # Check if we recently alerted for this face position
            if bbox_key in self._recent_faces:
                if time.time() - self._recent_faces[bbox_key] < self._face_cooldown:
                    continue
                    
            # Send immediate unknown alert
            fast_path_latency = (time.time() - capture_time) * 1000
            
            event = FaceEvent(
                event_type=EventType.UNKNOWN_ALERT,
                timestamp=time.time(),
                frame_id=frame_id,
                bbox=face.bbox,
                detection_confidence=face.confidence,
                detection_time_ms=detect_time_ms,
                total_latency_ms=fast_path_latency,
                snapshot=self._encode_snapshot(frame, face.bbox)
            )
            
            await self.notifier.notify(event)
            self._recent_faces[bbox_key] = time.time()
            
            print(f"[FastPath] UnknownAlert - latency: {fast_path_latency:.1f}ms")
            
        # Stage 3: Confirm path - recognition
        gallery = self.gallery.get_gallery() if self.gallery else {}
        
        for face in faces:
            recognize_start = time.time()
            result = self.recognizer.recognize(face, gallery)
            recognize_time_ms = (time.time() - recognize_start) * 1000
            
            total_latency_ms = (time.time() - capture_time) * 1000
            metrics.record_recognition(recognize_time_ms, result.is_known)
            metrics.record_total_latency(total_latency_ms)
            
            if result.is_known:
                # Known person - update alert
                event = FaceEvent(
                    event_type=EventType.KNOWN_PERSON,
                    timestamp=time.time(),
                    frame_id=frame_id,
                    bbox=face.bbox,
                    detection_confidence=face.confidence,
                    detection_time_ms=detect_time_ms,
                    person_id=result.person_id,
                    person_name=result.person_name,
                    recognition_confidence=result.confidence,
                    recognition_time_ms=recognize_time_ms,
                    total_latency_ms=total_latency_ms,
                    snapshot=self._encode_snapshot(frame, face.bbox)
                )
                
                await self.notifier.notify(event)
                print(f"[ConfirmPath] Known: {result.person_name} "
                      f"(conf: {result.confidence:.2f}, latency: {total_latency_ms:.1f}ms)")
                      
            else:
                # Confirmed unknown
                event = FaceEvent(
                    event_type=EventType.UNKNOWN_CONFIRMED,
                    timestamp=time.time(),
                    frame_id=frame_id,
                    bbox=face.bbox,
                    detection_confidence=face.confidence,
                    detection_time_ms=detect_time_ms,
                    recognition_time_ms=recognize_time_ms,
                    total_latency_ms=total_latency_ms,
                    snapshot=self._encode_snapshot(frame, face.bbox)
                )
                
                await self.notifier.notify(event)
                print(f"[ConfirmPath] Unknown confirmed - latency: {total_latency_ms:.1f}ms")
                
        # Cleanup old face tracking
        self._cleanup_recent_faces()
        
    def _get_bbox_key(self, bbox: tuple) -> str:
        """Create a key for tracking face positions"""
        # Quantize to grid to handle slight movements
        x, y, w, h = bbox
        grid_size = 50
        return f"{x//grid_size},{y//grid_size}"
        
    def _cleanup_recent_faces(self):
        """Remove old entries from recent faces tracking"""
        now = time.time()
        expired = [k for k, v in self._recent_faces.items() 
                   if now - v > self._face_cooldown * 2]
        for k in expired:
            del self._recent_faces[k]
            
    def _encode_snapshot(self, frame: np.ndarray, bbox: tuple) -> str:
        """Encode face region as base64 JPEG"""
        try:
            x, y, w, h = bbox
            # Add padding
            pad = 20
            x1 = max(0, x - pad)
            y1 = max(0, y - pad)
            x2 = min(frame.shape[1], x + w + pad)
            y2 = min(frame.shape[0], y + h + pad)
            
            face_region = frame[y1:y2, x1:x2]
            
            _, buffer = cv2.imencode('.jpg', face_region, 
                                      [cv2.IMWRITE_JPEG_QUALITY, 80])
            return base64.b64encode(buffer).decode('utf-8')
        except:
            return ""
            
    async def _send_frame_to_api(self, frame: np.ndarray):
        """Send frame to API for MJPEG streaming"""
        try:
            # Initialize client if needed
            if self._http_client is None:
                self._http_client = httpx.AsyncClient(timeout=1.0)
            
            # Encode full frame as JPEG
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            frame_b64 = base64.b64encode(buffer).decode('utf-8')
            
            # Send to API (fire and forget, don't wait)
            await self._http_client.post(
                self._frame_url,
                json={"frame": frame_b64}
            )
        except Exception as e:
            # Silently ignore errors to not slow down pipeline
            pass


async def main():
    """Main entry point"""
    pipeline = EdgeAIPipeline()
    
    # Setup signal handlers
    loop = asyncio.get_event_loop()
    
    def signal_handler():
        print("\n[Main] Received shutdown signal")
        loop.create_task(pipeline.shutdown())
        
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)
        
    try:
        await pipeline.initialize()
        await pipeline.run()
    except KeyboardInterrupt:
        pass
    finally:
        await pipeline.shutdown()
        
    # Print final metrics
    print("\n" + "=" * 50)
    print("Final Metrics:")
    print("=" * 50)
    all_metrics = metrics.get_all_metrics()
    print(f"Uptime: {all_metrics['uptime_seconds']:.1f}s")
    print(f"FPS: {all_metrics['fps']:.1f}")
    print(f"Total Latency p95: {all_metrics['total_latency']['p95']:.1f}ms")
    print(f"Total Latency p99: {all_metrics['total_latency']['p99']:.1f}ms")
    print(f"Counters: {all_metrics['counters']}")


if __name__ == "__main__":
    asyncio.run(main())
