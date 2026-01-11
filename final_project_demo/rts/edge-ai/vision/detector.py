"""
Face Detector using DeepFace
Wraps DeepFace detection with optimized settings for real-time processing
"""
import time
from typing import List, Optional, Tuple
import numpy as np
from dataclasses import dataclass
from deepface import DeepFace


@dataclass
class DetectedFace:
    """Detected face with bounding box and metadata"""
    face_image: np.ndarray
    bbox: Tuple[int, int, int, int]  # x, y, w, h
    confidence: float
    detection_time: float
    frame_id: int


class FaceDetector:
    """
    Face detector using DeepFace.
    Optimized for speed with configurable backend.
    """
    
    def __init__(
        self,
        detector_backend: str = "retinaface",
        min_confidence: float = 0.9,
        max_faces: int = 10
    ):
        """
        Initialize detector.
        
        Args:
            detector_backend: Detection model (retinaface, mtcnn, opencv, ssd, dlib)
            min_confidence: Minimum detection confidence
            max_faces: Maximum faces to return per frame
        """
        self.detector_backend = detector_backend
        self.min_confidence = min_confidence
        self.max_faces = max_faces
        
        # Warm up the detector
        self._warm_up()
        
    def _warm_up(self):
        """Warm up detector with a dummy image"""
        print(f"[Detector] Warming up {self.detector_backend}...")
        try:
            dummy = np.zeros((224, 224, 3), dtype=np.uint8)
            DeepFace.extract_faces(
                dummy,
                detector_backend=self.detector_backend,
                enforce_detection=False
            )
            print(f"[Detector] Warm-up complete")
        except Exception as e:
            print(f"[Detector] Warm-up failed: {e}")
            
    def detect(
        self,
        frame: np.ndarray,
        frame_id: int = 0
    ) -> List[DetectedFace]:
        """
        Detect faces in frame.
        
        Args:
            frame: BGR image from OpenCV
            frame_id: Frame identifier for tracking
            
        Returns:
            List of DetectedFace objects
        """
        start_time = time.time()
        detected_faces = []
        
        try:
            # DeepFace extract_faces returns list of dicts with:
            # - face: cropped face image (normalized)
            # - facial_area: dict with x, y, w, h
            # - confidence: detection confidence
            faces = DeepFace.extract_faces(
                frame,
                detector_backend=self.detector_backend,
                enforce_detection=False,
                align=True  # Align faces for better recognition
            )
            
            detection_time = time.time() - start_time
            
            for face_data in faces[:self.max_faces]:
                confidence = face_data.get("confidence", 0)
                
                if confidence < self.min_confidence:
                    continue
                    
                facial_area = face_data.get("facial_area", {})
                bbox = (
                    facial_area.get("x", 0),
                    facial_area.get("y", 0),
                    facial_area.get("w", 0),
                    facial_area.get("h", 0)
                )
                
                # Get face image (DeepFace returns normalized 0-1 float)
                face_img = face_data.get("face", None)
                if face_img is not None:
                    # Convert back to uint8 for consistency
                    if face_img.max() <= 1.0:
                        face_img = (face_img * 255).astype(np.uint8)
                        
                detected_faces.append(DetectedFace(
                    face_image=face_img,
                    bbox=bbox,
                    confidence=confidence,
                    detection_time=detection_time,
                    frame_id=frame_id
                ))
                
        except Exception as e:
            print(f"[Detector] Detection error: {e}")
            
        return detected_faces
        
    def detect_any(self, frame: np.ndarray) -> bool:
        """
        Quick check if any face is present.
        Used for fast-path unknown alert.
        
        Args:
            frame: BGR image from OpenCV
            
        Returns:
            True if at least one face detected
        """
        try:
            faces = DeepFace.extract_faces(
                frame,
                detector_backend=self.detector_backend,
                enforce_detection=False,
                align=False  # Skip alignment for speed
            )
            return len(faces) > 0 and faces[0].get("confidence", 0) > self.min_confidence
        except:
            return False
