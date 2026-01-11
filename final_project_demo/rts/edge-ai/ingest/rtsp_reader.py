"""
RTSP Reader with low-latency frame capture
Implements drop-frame strategy to prevent buffer accumulation
"""
import cv2
import time
import threading
import queue
from typing import Optional, Tuple
import numpy as np
from dataclasses import dataclass


@dataclass
class Frame:
    """Frame data with metadata"""
    image: np.ndarray
    timestamp: float
    frame_id: int


class RTSPReader:
    """
    Low-latency RTSP reader that drops old frames to maintain real-time processing.
    Uses a separate thread for capture to prevent blocking.
    """
    
    def __init__(
        self,
        rtsp_url: str,
        fps_limit: int = 10,
        buffer_size: int = 2,
        reconnect_delay: float = 5.0
    ):
        self.rtsp_url = rtsp_url
        self.fps_limit = fps_limit
        self.buffer_size = buffer_size
        self.reconnect_delay = reconnect_delay
        
        self._frame_queue: queue.Queue[Frame] = queue.Queue(maxsize=buffer_size)
        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
        self._frame_count = 0
        self._last_frame_time = 0.0
        self._min_frame_interval = 1.0 / fps_limit
        
        # Stats
        self.dropped_frames = 0
        self.captured_frames = 0
        self.reconnect_count = 0
        
    def start(self):
        """Start the capture thread"""
        if self._running:
            return
            
        self._running = True
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
        print(f"[RTSPReader] Started capturing from {self.rtsp_url}")
        
    def stop(self):
        """Stop the capture thread"""
        self._running = False
        if self._capture_thread:
            self._capture_thread.join(timeout=2.0)
        print("[RTSPReader] Stopped")
        
    def get_frame(self, timeout: float = 1.0) -> Optional[Frame]:
        """
        Get the latest frame, dropping older frames.
        Non-blocking with timeout.
        """
        frame = None
        
        # Drain queue and keep only the latest frame
        while True:
            try:
                frame = self._frame_queue.get_nowait()
            except queue.Empty:
                break
                
        if frame is None:
            # Wait for new frame if queue was empty
            try:
                frame = self._frame_queue.get(timeout=timeout)
            except queue.Empty:
                return None
                
        return frame
        
    def _capture_loop(self):
        """Main capture loop running in separate thread"""
        cap = None
        
        while self._running:
            try:
                # Open capture if needed
                if cap is None or not cap.isOpened():
                    cap = self._create_capture()
                    if cap is None:
                        time.sleep(self.reconnect_delay)
                        self.reconnect_count += 1
                        continue
                
                # Read frame
                ret, frame = cap.read()
                if not ret:
                    print("[RTSPReader] Failed to read frame, reconnecting...")
                    cap.release()
                    cap = None
                    continue
                
                # FPS limiting
                current_time = time.time()
                if current_time - self._last_frame_time < self._min_frame_interval:
                    continue
                    
                self._last_frame_time = current_time
                self._frame_count += 1
                self.captured_frames += 1
                
                # Create frame object
                frame_obj = Frame(
                    image=frame,
                    timestamp=current_time,
                    frame_id=self._frame_count
                )
                
                # Try to put in queue, drop old if full
                try:
                    self._frame_queue.put_nowait(frame_obj)
                except queue.Full:
                    # Drop oldest frame
                    try:
                        self._frame_queue.get_nowait()
                        self.dropped_frames += 1
                    except queue.Empty:
                        pass
                    self._frame_queue.put_nowait(frame_obj)
                    
            except Exception as e:
                print(f"[RTSPReader] Error in capture loop: {e}")
                if cap:
                    cap.release()
                cap = None
                time.sleep(self.reconnect_delay)
                
        if cap:
            cap.release()
            
    def _create_capture(self) -> Optional[cv2.VideoCapture]:
        """Create OpenCV capture with optimized settings for RTSP"""
        print(f"[RTSPReader] Connecting to {self.rtsp_url}...")
        
        # Use GStreamer pipeline for better RTSP handling
        gst_pipeline = (
            f"rtspsrc location={self.rtsp_url} latency=0 buffer-mode=auto ! "
            "rtph264depay ! h264parse ! avdec_h264 ! "
            "videoconvert ! video/x-raw,format=BGR ! appsink drop=true"
        )
        
        # Try GStreamer first
        cap = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
        
        if not cap.isOpened():
            print("[RTSPReader] GStreamer failed, falling back to FFmpeg...")
            # Fallback to FFmpeg
            cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
            
            if cap.isOpened():
                # Set buffer size to minimum
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                
        if cap.isOpened():
            print("[RTSPReader] Connected successfully")
            return cap
        else:
            print("[RTSPReader] Failed to connect")
            return None
            
    def get_stats(self) -> dict:
        """Get capture statistics"""
        return {
            "captured_frames": self.captured_frames,
            "dropped_frames": self.dropped_frames,
            "reconnect_count": self.reconnect_count,
            "queue_size": self._frame_queue.qsize(),
            "fps_limit": self.fps_limit
        }
