"""
Metrics Collector
Tracks FPS, latency percentiles, and drop rates
"""
import time
import threading
from typing import List, Dict, Any
from dataclasses import dataclass
from collections import deque
import statistics


@dataclass
class LatencyStats:
    """Latency statistics"""
    p50: float
    p95: float
    p99: float
    min: float
    max: float
    avg: float
    count: int


class MetricsCollector:
    """
    Collects and computes real-time metrics.
    Thread-safe for use across pipeline components.
    """
    
    def __init__(self, window_size: int = 1000):
        """
        Initialize collector.
        
        Args:
            window_size: Number of samples to keep for percentile calculations
        """
        self.window_size = window_size
        self._lock = threading.Lock()
        
        # Latency tracking
        self._detection_latencies: deque = deque(maxlen=window_size)
        self._recognition_latencies: deque = deque(maxlen=window_size)
        self._total_latencies: deque = deque(maxlen=window_size)
        
        # FPS tracking
        self._frame_times: deque = deque(maxlen=100)
        self._last_frame_time = 0.0
        
        # Counters
        self._counters = {
            "frames_processed": 0,
            "frames_dropped": 0,
            "faces_detected": 0,
            "faces_recognized": 0,
            "unknown_alerts": 0,
            "known_detections": 0
        }
        
        # Start time
        self._start_time = time.time()
        
    def record_frame(self):
        """Record frame processing for FPS calculation"""
        now = time.time()
        with self._lock:
            if self._last_frame_time > 0:
                self._frame_times.append(now - self._last_frame_time)
            self._last_frame_time = now
            self._counters["frames_processed"] += 1
            
    def record_drop(self, count: int = 1):
        """Record dropped frames"""
        with self._lock:
            self._counters["frames_dropped"] += count
            
    def record_detection(self, latency_ms: float, face_count: int):
        """Record detection latency"""
        with self._lock:
            self._detection_latencies.append(latency_ms)
            self._counters["faces_detected"] += face_count
            
    def record_recognition(self, latency_ms: float, is_known: bool):
        """Record recognition result"""
        with self._lock:
            self._recognition_latencies.append(latency_ms)
            if is_known:
                self._counters["faces_recognized"] += 1
                self._counters["known_detections"] += 1
            else:
                self._counters["unknown_alerts"] += 1
                
    def record_total_latency(self, latency_ms: float):
        """Record total pipeline latency"""
        with self._lock:
            self._total_latencies.append(latency_ms)
            
    def get_fps(self) -> float:
        """Get current FPS"""
        with self._lock:
            if len(self._frame_times) < 2:
                return 0.0
            avg_interval = statistics.mean(self._frame_times)
            return 1.0 / avg_interval if avg_interval > 0 else 0.0
            
    def get_detection_latency(self) -> LatencyStats:
        """Get detection latency stats"""
        with self._lock:
            return self._compute_stats(list(self._detection_latencies))
            
    def get_recognition_latency(self) -> LatencyStats:
        """Get recognition latency stats"""
        with self._lock:
            return self._compute_stats(list(self._recognition_latencies))
            
    def get_total_latency(self) -> LatencyStats:
        """Get total pipeline latency stats"""
        with self._lock:
            return self._compute_stats(list(self._total_latencies))
            
    def get_counters(self) -> Dict[str, int]:
        """Get counter values"""
        with self._lock:
            return dict(self._counters)
            
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all metrics as a dictionary"""
        uptime = time.time() - self._start_time
        
        return {
            "uptime_seconds": uptime,
            "fps": self.get_fps(),
            "detection_latency": self._stats_to_dict(self.get_detection_latency()),
            "recognition_latency": self._stats_to_dict(self.get_recognition_latency()),
            "total_latency": self._stats_to_dict(self.get_total_latency()),
            "counters": self.get_counters()
        }
        
    def _compute_stats(self, values: List[float]) -> LatencyStats:
        """Compute percentile statistics"""
        if not values:
            return LatencyStats(0, 0, 0, 0, 0, 0, 0)
            
        sorted_vals = sorted(values)
        n = len(sorted_vals)
        
        return LatencyStats(
            p50=sorted_vals[int(n * 0.50)] if n > 0 else 0,
            p95=sorted_vals[int(n * 0.95)] if n > 0 else 0,
            p99=sorted_vals[int(n * 0.99)] if n > 0 else 0,
            min=min(sorted_vals),
            max=max(sorted_vals),
            avg=statistics.mean(sorted_vals),
            count=n
        )
        
    def _stats_to_dict(self, stats: LatencyStats) -> Dict[str, float]:
        """Convert LatencyStats to dict"""
        return {
            "p50": round(stats.p50, 2),
            "p95": round(stats.p95, 2),
            "p99": round(stats.p99, 2),
            "min": round(stats.min, 2),
            "max": round(stats.max, 2),
            "avg": round(stats.avg, 2),
            "count": stats.count
        }


# Global metrics instance
metrics = MetricsCollector()
