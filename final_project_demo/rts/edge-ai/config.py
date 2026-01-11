"""
Edge AI Service Configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # RTSP Configuration
    rtsp_url: str = "rtsp://localhost:8554/camera"
    fps_limit: int = 10
    
    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # DeepFace Configuration
    detector_backend: str = "retinaface"  # retinaface, mtcnn, opencv, ssd
    recognition_model: str = "ArcFace"    # ArcFace, Facenet, VGG-Face
    
    # Recognition Thresholds
    unknown_alert_threshold: float = 0.6  # Cosine distance threshold
    recognition_threshold: float = 0.4    # Lower = more strict matching
    
    # Notification
    webhook_url: Optional[str] = "http://localhost:8000/api/events"
    enable_speaker: bool = False
    
    # Performance
    skip_frames: int = 2  # Process every Nth frame
    max_faces: int = 10   # Maximum faces to process per frame
    
    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
