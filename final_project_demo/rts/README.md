# 🎯 Real-Time Face Recognition System

Hệ thống nhận diện khuôn mặt thời gian thực với kiến trúc dual-path, được triển khai hoàn toàn bằng Docker.

![Architecture](https://img.shields.io/badge/Architecture-Microservices-blue)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Python](https://img.shields.io/badge/Python-3.11-3776AB)
![React](https://img.shields.io/badge/React-18-61DAFB)

## � Tính năng chính

### ⚡ Dual-Path Processing Strategy
- **Fast Path**: Phát hiện khuôn mặt và cảnh báo ngay lập tức (target < 200ms)
- **Confirm Path**: Nhận diện đầy đủ để xác định người quen/lạ (target < 1000ms)

### 📊 Real-time Dashboard
- **Hero Stats**: Latency P95, Processing Rate, Recognition Rate
- **Latency Gauges**: P50/P95/P99 với target indicators
- **Event Distribution**: Stacked bar visualization
- **Live Video Stream**: WebRTC/HLS từ camera
- **Live Events Feed**: Real-time detection updates

### 🔧 Core Features
- Ingest RTSP stream từ IP camera
- Face detection với RetinaFace
- Face recognition với ArcFace
- Person enrollment qua web UI
- WebSocket real-time updates
- Metrics tracking với percentiles

## 🏗️ Kiến trúc hệ thống

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Camera    │────▶│  Edge AI    │────▶│     API     │
│   (RTSP)    │     │  (Python)   │     │  (FastAPI)  │
└─────────────┘     └──────┬──────┘     └──────┬──────┘
                           │                   │
                    ┌──────▼──────┐     ┌──────▼──────┐
                    │   MediaMTX  │     │    Redis    │
                    │  (Streaming)│     │   (Cache)   │
                    └──────┬──────┘     └─────────────┘
                           │
                    ┌──────▼──────┐
                    │  Dashboard  │
                    │   (React)   │
                    └─────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Camera RTSP stream

### 1. Clone và cấu hình

```bash
# Clone repository
git clone <repo-url>
cd rts

# Copy và chỉnh sửa .env
cp .env.example .env

# Cập nhật RTSP_URL trong .env
RTSP_URL=rtsp://username:password@camera-ip:port/path
```

### 2. Khởi động hệ thống

```bash
# Build và chạy tất cả services
docker-compose up -d --build

# Xem logs
docker-compose logs -f
```

### 3. Truy cập Dashboard

- **Dashboard**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **WebRTC Stream**: http://localhost:8889/camera/

## � Cấu trúc dự án

```
rts/
├── docker-compose.yml      # Service orchestration
├── .env.example            # Environment template
│
├── edge-ai/                # Face detection & recognition
│   ├── main.py             # Main pipeline
│   ├── config.py           # Configuration
│   ├── ingest/
│   │   ├── rtsp_reader.py  # RTSP stream reader
│   │   └── republisher.py  # FFmpeg RTSP republisher
│   ├── vision/
│   │   ├── detector.py     # Face detector (RetinaFace)
│   │   └── recognizer.py   # Face recognizer (ArcFace)
│   ├── store/
│   │   └── gallery.py      # Redis gallery store
│   ├── notify/
│   │   └── adapters.py     # Notification adapters
│   └── metrics/
│       └── collector.py    # Metrics collection
│
├── api/                    # Backend API
│   ├── main.py             # FastAPI app
│   ├── routers/
│   │   ├── persons.py      # Person CRUD & enrollment
│   │   ├── events.py       # Event logging & stats
│   │   ├── ws.py           # WebSocket endpoint
│   │   └── stream.py       # MJPEG streaming
│   ├── services/
│   │   └── metrics.py      # Metrics aggregation
│   └── models/
│       └── schemas.py      # Pydantic schemas
│
├── web/                    # React Dashboard
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   │   ├── RealtimeMetrics.jsx
│   │   │   ├── LatencyGauge.jsx
│   │   │   ├── EventDistribution.jsx
│   │   │   ├── LatencyChart.jsx
│   │   │   ├── LiveEvents.jsx
│   │   │   ├── PersonManager.jsx
│   │   │   └── VideoStream.jsx
│   │   └── hooks/
│   │       └── useWebSocket.js
│   └── nginx.conf
│
└── mediamtx/               # Media server
    └── mediamtx.yml        # MediaMTX configuration
```

## � API Endpoints

### Events
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/events` | Nhận event từ Edge AI |
| GET | `/api/events` | List events với filters |
| GET | `/api/events/stats` | Event statistics |
| DELETE | `/api/events` | Clear old events |

### Persons
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/persons` | List all persons |
| POST | `/api/persons` | Create & enroll person |
| GET | `/api/persons/{id}` | Get person details |
| DELETE | `/api/persons/{id}` | Delete person |

### Metrics
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/metrics` | Real-time metrics |
| GET | `/api/stream/status` | Stream status |
| GET | `/api/stream/mjpeg` | MJPEG stream |

### WebSocket
| Endpoint | Description |
|----------|-------------|
| `ws://localhost:8000/ws/events` | Real-time event stream |

## ⚙️ Configuration

### Environment Variables (.env)

```bash
# Camera
RTSP_URL=rtsp://admin:password@192.168.1.x:554/stream

# AI Models
DETECTOR_BACKEND=retinaface    # opencv, ssd, mtcnn, retinaface
RECOGNITION_MODEL=ArcFace      # VGG-Face, Facenet, ArcFace

# Thresholds
RECOGNITION_THRESHOLD=0.6      # Cosine similarity threshold
UNKNOWN_ALERT_THRESHOLD=0.4    # Alert sensitivity

# Processing
FPS_LIMIT=10                   # Max frames per second
SKIP_FRAMES=2                  # Skip N frames between processing

# Redis
REDIS_HOST=redis
REDIS_PORT=6379

# API
WEBHOOK_URL=http://api:8000/api/events
```

## 📈 Metrics Explanation

| Metric | Description |
|--------|-------------|
| **FPS** | Detections per second |
| **Detection P99** | 99th percentile detection latency |
| **Total P95** | 95th percentile end-to-end latency |
| **Recognition Rate** | % of faces recognized as known |
| **Fast-Path Alerts** | Immediate unknown alerts sent |
| **Known Persons** | Faces matched to gallery |
| **Unknown Confirmed** | Faces confirmed as unknown |

## 🎥 Live Video Streaming

Hệ thống sử dụng **FFmpeg republisher** trong Edge AI để forward RTSP stream tới MediaMTX:

```
Camera RTSP → Edge AI (FFmpeg) → MediaMTX → WebRTC/HLS → Browser
```

Truy cập:
- **WebRTC**: http://localhost:8889/camera/
- **HLS**: http://localhost:8888/camera/

## � Person Enrollment

1. Mở Dashboard → tab **Persons**
2. Nhập tên và upload ảnh mặt rõ ràng
3. Click **Add Person**
4. Hệ thống tự động extract embedding và lưu vào Redis
5. Edge AI sẽ sync gallery mỗi 30 giây

## 🐛 Troubleshooting

### Edge AI không detect face
```bash
docker-compose logs edge-ai | tail -50
```
Kiểm tra RTSP URL và camera connection.

### Dashboard không hiển thị events
```bash
# Check WebSocket connection
docker-compose logs api | grep WebSocket

# Check events in database
curl http://localhost:8000/api/events?limit=5
```

### Video stream không hoạt động
```bash
# Check MediaMTX
docker-compose logs mediamtx | tail -20

# Should see: "is publishing to path 'camera'"
```

### Recognition không nhận diện
```bash
# Check gallery loaded
docker-compose logs edge-ai | grep Gallery

# Verify persons in Redis
docker exec rts-redis redis-cli SMEMBERS rts:gallery
```

## 🔄 Restart Services

```bash
# Restart all
docker-compose restart

# Restart specific service
docker-compose restart edge-ai

# Rebuild và restart
docker-compose up -d --build edge-ai
```

## � Performance Targets

| Metric | Target | Current |
|--------|--------|---------|
| Fast-Path Latency | < 200ms | ~550ms |
| End-to-End Latency | < 1000ms | ~650ms |
| Processing Rate | > 1 fps | ~1.5 fps |

> **Note**: Latency phụ thuộc vào hardware. Có thể giảm bằng cách sử dụng GPU hoặc model nhẹ hơn (opencv detector).

## �️ Development

### Run locally (without Docker)

```bash
# API
cd api
pip install -r requirements.txt
uvicorn main:app --reload

# Web
cd web
npm install
npm run dev

# Edge AI
cd edge-ai
pip install -r requirements.txt
python main.py
```

## 📝 License

MIT License

---

Built with ❤️ for real-time face recognition
