# 🔍 Phân Tích Hệ Thống Real-Time Face Recognition

## Tổng Quan Dự Án

Đây là hệ thống nhận diện khuôn mặt thời gian thực với kiến trúc microservices, triển khai bằng Docker. Hệ thống được thiết kế với chiến lược **Dual-Path Processing** để đảm bảo độ trễ thấp.

---

## 1. ⏱️ Lập Lịch Thời Gian Thực (Real-Time Scheduling)

### Chiến Lược Dual-Path Processing

Dự án sử dụng chiến lược lập lịch ưu tiên hai đường dẫn:

| Path | Mục tiêu | Độ trễ target |
|------|----------|---------------|
| **Fast Path** | Phát hiện & cảnh báo ngay lập tức | < 200ms |
| **Confirm Path** | Nhận diện đầy đủ danh tính | < 1000ms |

### Cơ Chế Lập Lịch

```mermaid
graph LR
    A[Frame Input] --> B[Detection]
    B --> C{Face Found?}
    C -->|Yes| D[Fast Path<br/>UNKNOWN_ALERT]
    D --> E[Confirm Path<br/>Recognition]
    E --> F{Known?}
    F -->|Yes| G[KNOWN_PERSON]
    F -->|No| H[UNKNOWN_CONFIRMED]
    C -->|No| I[Skip]
```

### Priority Queue trong NotificationManager

File: [adapters.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/notify/adapters.py)

```python
async def notify(self, event: FaceEvent):
    if event.event_type == EventType.UNKNOWN_ALERT:
        # Send immediately for fast-path (HIGH PRIORITY)
        await self._send_all(event)
    else:
        # Queue for background sending (LOWER PRIORITY)
        await self._queue.put(event)
```

### FPS Limiting & Frame Skipping

File: [rtsp_reader.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/ingest/rtsp_reader.py)

| Tham số | Giá trị mặc định | Mục đích |
|---------|------------------|----------|
| `fps_limit` | 10 | Giới hạn frame/giây tối đa |
| `skip_frames` | 2 | Xử lý mỗi frame thứ N |
| `buffer_size` | 2 | Kích thước buffer nhỏ để giảm latency |

### Drop-Frame Strategy

```python
# Try to put in queue, drop old if full
try:
    self._frame_queue.put_nowait(frame_obj)
except queue.Full:
    # Drop oldest frame to maintain real-time
    self._frame_queue.get_nowait()
    self.dropped_frames += 1
    self._frame_queue.put_nowait(frame_obj)
```

> [!IMPORTANT]
> Hệ thống ưu tiên **tính thời gian thực** hơn **tính đầy đủ** - sẵn sàng bỏ frame cũ để đảm bảo xử lý frame mới nhất.

---

## 2. 🖥️ Hệ Điều Hành Thời Gian Thực (Real-Time OS)

### Kiến Trúc Container-Based

Dự án **không chạy trên RTOS truyền thống** (như FreeRTOS, VxWorks) mà sử dụng mô hình **soft real-time** trên Linux thông qua Docker containers.

```
┌─────────────────────────────────────────────────────┐
│                    Docker Engine                     │
├─────────────┬─────────────┬─────────────┬───────────┤
│   Edge-AI   │     API     │   MediaMTX  │    Web    │
│  (Python +  │  (FastAPI)  │  (Golang)   │  (React)  │
│   asyncio)  │             │             │           │
├─────────────┴─────────────┴─────────────┴───────────┤
│                    Redis 7-Alpine                    │
└─────────────────────────────────────────────────────┘
```

### Async I/O với Python asyncio

File: [main.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/main.py)

- **Event Loop**: Sử dụng `asyncio` để xử lý concurrent I/O-bound tasks
- **Non-blocking**: Các thao tác network (HTTP, WebSocket) không block main thread
- **Signal Handlers**: Xử lý graceful shutdown với `SIGINT`, `SIGTERM`

```python
# Setup signal handlers
loop = asyncio.get_event_loop()
for sig in (signal.SIGINT, signal.SIGTERM):
    loop.add_signal_handler(sig, signal_handler)
```

### Thread Management

| Component | Threading Model | Mục đích |
|-----------|-----------------|----------|
| RTSPReader | Daemon thread | Capture frames liên tục |
| RTSPRepublisher | Daemon thread | Forward stream đến MediaMTX |
| MetricsCollector | Thread-safe với Lock | Thu thập metrics |

File: [collector.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/metrics/collector.py)

```python
class MetricsCollector:
    def __init__(self, window_size: int = 1000):
        self._lock = threading.Lock()  # Thread-safe access
        
    def record_frame(self):
        with self._lock:
            self._counters["frames_processed"] += 1
```

### Docker Orchestration

File: [docker-compose.yml](file:///Users/udy/rtos/final_project_demo/rts/docker-compose.yml)

- **Health Checks**: API service có health check interval 10s
- **Dependency Management**: `depends_on` với `service_healthy` condition
- **Auto-restart**: MediaMTX có `restart: unless-stopped`

> [!NOTE]
> Đây là **soft real-time system** - đảm bảo thời gian đáp ứng "hầu hết thời gian" nhưng không có hard deadline guarantee như RTOS thực sự.

---

## 3. 📊 Cơ Sở Dữ Liệu Thời Gian Thực (Real-Time Database)

### Redis - In-Memory Database

Dự án sử dụng **Redis 7-Alpine** làm real-time database chính.

```mermaid
graph TB
    subgraph Redis
        A[rts:gallery<br/>SET - Person IDs]
        B[rts:person:{id}<br/>HASH - Person Data]
        C[Embedding Bytes]
    end
    
    D[Edge-AI] --> |Load Gallery| A
    D --> |Get Person| B
    E[API] --> |CRUD Operations| A
    E --> |Store Embedding| B
```

### Cấu Trúc Dữ Liệu

File: [gallery.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/store/gallery.py)

| Key Pattern | Type | Nội dung |
|-------------|------|----------|
| `rts:gallery` | SET | Danh sách tất cả person IDs |
| `rts:person:{id}` | HASH | `name`, `embedding`, `embedding_shape`, `created_at`, `metadata` |

### AOF Persistence

```yaml
command: redis-server --appendonly yes --appendfsync everysec
```

- **appendonly yes**: Bật Append-Only File persistence
- **appendfsync everysec**: Sync mỗi giây (balance giữa hiệu năng và độ bền)

### Local Cache Strategy

```python
class GalleryStore:
    def __init__(self):
        # Local cache for fast access
        self._cache: Dict[str, Dict[str, Any]] = {}
        
    def get_gallery(self):
        # Check if we need to reload (every 30 seconds)
        if current_time - self._last_reload > 30:
            if current_count != len(self._cache):
                return self.load_gallery()
        return self._cache
```

| Cơ chế | Mô tả |
|--------|-------|
| **In-memory cache** | Cache toàn bộ gallery trong Python dict |
| **Lazy reload** | Chỉ reload khi count thay đổi |
| **30s interval** | Kiểm tra thay đổi mỗi 30 giây |

### SQLite cho Events

File: [events.db](file:///Users/udy/rtos/final_project_demo/rts/api/events.db) (~35MB)

- API lưu trữ events vào SQLite (file-based)
- Phù hợp cho historical data, không phải hot path

> [!TIP]
> Redis đảm bảo latency thấp (< 1ms) cho face embedding lookup, critical cho real-time recognition.

---

## 4. 📡 Truyền Thông Thời Gian Thực (Real-Time Communication)

### Kiến Trúc Truyền Thông

```mermaid
sequenceDiagram
    participant Camera
    participant EdgeAI
    participant MediaMTX
    participant API
    participant WebSocket
    participant Dashboard
    
    Camera->>EdgeAI: RTSP Stream
    EdgeAI->>MediaMTX: FFmpeg Republish
    MediaMTX->>Dashboard: WebRTC/HLS
    EdgeAI->>API: HTTP POST /api/events
    API->>WebSocket: Broadcast Event
    WebSocket->>Dashboard: Real-time Update
```

### WebSocket Streaming

File: [ws.py](file:///Users/udy/rtos/final_project_demo/rts/api/routers/ws.py)

```python
@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    await websocket.accept()
    
    async def on_event(event: dict):
        await websocket.send_json({
            "type": "face_event",
            "data": event
        })
    
    # Register listener
    add_event_listener(on_event)
```

| Feature | Giá trị |
|---------|---------|
| **Heartbeat** | 30 giây timeout |
| **Ping/Pong** | Keepalive mechanism |
| **Auto cleanup** | Tự động remove client khi disconnect |

### HTTP Webhook Adapter

File: [adapters.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/notify/adapters.py)

```python
class WebhookAdapter(NotifyAdapter):
    def __init__(self, url: str, timeout: float = 5.0, max_retries: int = 2):
        self.client = httpx.AsyncClient(timeout=timeout)
```

| Tham số | Giá trị |
|---------|---------|
| `timeout` | 5.0s |
| `max_retries` | 2 lần |
| **Retry backoff** | 0.1s × (attempt + 1) |

### Video Streaming Pipeline

```
Camera RTSP → Edge-AI (FFmpeg) → MediaMTX → WebRTC/HLS → Browser
```

| Protocol | Port | Đặc điểm |
|----------|------|----------|
| **RTSP** | 8554 | Low latency, professional cameras |
| **WebRTC** | 8889 | Ultra-low latency (~100-500ms) |
| **HLS** | 8888 | Fallback, higher latency |

### MJPEG Frame Streaming

```python
# Send frame to API for MJPEG streaming (every 3rd frame)
if frame_id % 3 == 0:
    await self._send_frame_to_api(frame)
```

---

## 📈 Tổng Hợp & Đánh Giá

### Ma Trận Tính Năng Real-Time

| Khía cạnh | Công nghệ | Đánh giá |
|-----------|-----------|----------|
| **Scheduling** | Priority Queue + Dual-Path | ⭐⭐⭐⭐ Rất tốt |
| **OS** | Docker + asyncio (Soft RT) | ⭐⭐⭐ Khá |
| **Database** | Redis in-memory + local cache | ⭐⭐⭐⭐⭐ Xuất sắc |
| **Communication** | WebSocket + WebRTC | ⭐⭐⭐⭐ Rất tốt |

### Performance Metrics

| Metric | Target | Thực tế |
|--------|--------|---------|
| Fast-Path Latency | < 200ms | ~550ms |
| End-to-End Latency | < 1000ms | ~650ms |
| Processing Rate | > 1 fps | ~1.5 fps |

> [!WARNING]
> Fast-Path chưa đạt target 200ms. Cần xem xét:
> - Sử dụng GPU cho inference
> - Model nhẹ hơn (opencv detector thay vì retinaface)
> - Tối ưu image preprocessing

### Điểm Mạnh

1. ✅ **Dual-Path Architecture** - Tách biệt fast-path và confirm-path
2. ✅ **Drop-frame Strategy** - Ưu tiên tính real-time
3. ✅ **In-memory Caching** - Redis + local cache giảm latency lookup
4. ✅ **WebSocket Real-time** - Push events ngay lập tức
5. ✅ **Containerized** - Dễ deploy và scale

### Điểm Cần Cải Thiện

1. ⚠️ **Soft Real-time** - Không có hard deadline guarantee
2. ⚠️ **Fast-path latency** - Chưa đạt target 200ms
3. ⚠️ **Single Redis instance** - Potential single point of failure
4. ⚠️ **No GPU support** - Inference chậm trên CPU

---

## 📚 Tham Khảo Code Chính

| Component | File |
|-----------|------|
| Main Pipeline | [main.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/main.py) |
| RTSP Reader | [rtsp_reader.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/ingest/rtsp_reader.py) |
| Notification | [adapters.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/notify/adapters.py) |
| Gallery Store | [gallery.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/store/gallery.py) |
| Metrics | [collector.py](file:///Users/udy/rtos/final_project_demo/rts/edge-ai/metrics/collector.py) |
| WebSocket | [ws.py](file:///Users/udy/rtos/final_project_demo/rts/api/routers/ws.py) |
| API Metrics | [metrics.py](file:///Users/udy/rtos/final_project_demo/rts/api/services/metrics.py) |
