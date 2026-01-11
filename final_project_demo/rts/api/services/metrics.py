"""
Metrics Service - Aggregate and compute metrics
"""
import os
import time
from typing import Dict, Any, List
from collections import deque
import statistics
import redis

from models.schemas import LatencyMetrics, MetricsResponse


class MetricsService:
    """
    Aggregates metrics from Edge AI service.
    Stores recent metrics in memory for dashboard display.
    """
    
    def __init__(self, window_size: int = 1000):
        self.window_size = window_size
        
        # Latency samples
        self._detection_latencies: deque = deque(maxlen=window_size)
        self._recognition_latencies: deque = deque(maxlen=window_size)
        self._total_latencies: deque = deque(maxlen=window_size)
        
        # FPS tracking
        self._fps_samples: deque = deque(maxlen=100)
        
        # Counters
        self._counters = {
            "events_received": 0,
            "unknown_alerts": 0,
            "known_persons": 0,
            "unknown_confirmed": 0
        }
        
        self._start_time = time.time()
        
    def record_event(self, event_data: Dict[str, Any]):
        """Record metrics from an event"""
        event_type = event_data.get("event_type", "")
        
        self._counters["events_received"] += 1
        
        if event_type == "unknown_alert":
            self._counters["unknown_alerts"] += 1
        elif event_type == "known_person":
            self._counters["known_persons"] += 1
        elif event_type == "unknown_confirmed":
            self._counters["unknown_confirmed"] += 1
            
        # Record latencies
        detection_time = event_data.get("detection_time_ms", 0)
        recognition_time = event_data.get("recognition_time_ms", 0)
        total_latency = event_data.get("total_latency_ms", 0)
        
        if detection_time > 0:
            self._detection_latencies.append(detection_time)
        if recognition_time > 0:
            self._recognition_latencies.append(recognition_time)
        if total_latency > 0:
            self._total_latencies.append(total_latency)
            
    def record_fps(self, fps: float):
        """Record FPS sample"""
        self._fps_samples.append(fps)
        
    def get_metrics(self) -> MetricsResponse:
        """Get current metrics"""
        uptime = time.time() - self._start_time
        
        # Calculate FPS from recent event rate (last 10 seconds)
        if self._fps_samples:
            fps = statistics.mean(self._fps_samples)
        elif uptime > 0:
            # Approximate from total events / uptime
            fps = self._counters["events_received"] / uptime if uptime > 0 else 0
        else:
            fps = 0
        
        return MetricsResponse(
            fps=round(fps, 2),
            uptime_seconds=round(uptime, 1),
            detection_latency=self._compute_latency_metrics(list(self._detection_latencies)),
            recognition_latency=self._compute_latency_metrics(list(self._recognition_latencies)),
            total_latency=self._compute_latency_metrics(list(self._total_latencies)),
            counters=dict(self._counters)
        )
        
    def _compute_latency_metrics(self, values: List[float]) -> LatencyMetrics:
        """Compute percentile metrics"""
        if not values:
            return LatencyMetrics()
            
        sorted_vals = sorted(values)
        n = len(sorted_vals)
        
        return LatencyMetrics(
            p50=round(sorted_vals[int(n * 0.5)], 2) if n > 0 else 0,
            p95=round(sorted_vals[int(n * 0.95)], 2) if n > 0 else 0,
            p99=round(sorted_vals[int(n * 0.99)], 2) if n > 0 else 0,
            min=round(min(sorted_vals), 2),
            max=round(max(sorted_vals), 2),
            avg=round(statistics.mean(sorted_vals), 2),
            count=n
        )


# Global metrics instance
metrics_service = MetricsService()
