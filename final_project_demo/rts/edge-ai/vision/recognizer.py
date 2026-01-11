"""
Face Recognizer using DeepFace
Computes embeddings and matches against gallery
"""
import time
from typing import List, Optional, Tuple, Dict, Any
import numpy as np
from dataclasses import dataclass
from deepface import DeepFace

from .detector import DetectedFace


@dataclass
class RecognitionResult:
    """Recognition result for a detected face"""
    face: DetectedFace
    is_known: bool
    person_id: Optional[str] = None
    person_name: Optional[str] = None
    confidence: float = 0.0
    distance: float = 1.0
    embedding: Optional[np.ndarray] = None
    recognition_time: float = 0.0


class FaceRecognizer:
    """
    Face recognizer using DeepFace embeddings.
    Matches faces against a gallery of known persons.
    """
    
    def __init__(
        self,
        model_name: str = "ArcFace",
        distance_metric: str = "cosine",
        threshold: float = 0.4
    ):
        """
        Initialize recognizer.
        
        Args:
            model_name: Recognition model (ArcFace, Facenet, VGG-Face, etc.)
            distance_metric: Distance metric (cosine, euclidean, euclidean_l2)
            threshold: Distance threshold for matching (lower = more strict)
        """
        self.model_name = model_name
        self.distance_metric = distance_metric
        self.threshold = threshold
        
        # Cache for model warm-up
        self._warm_up()
        
    def _warm_up(self):
        """Warm up recognition model"""
        print(f"[Recognizer] Warming up {self.model_name}...")
        try:
            dummy = np.zeros((224, 224, 3), dtype=np.uint8)
            DeepFace.represent(
                dummy,
                model_name=self.model_name,
                enforce_detection=False
            )
            print(f"[Recognizer] Warm-up complete")
        except Exception as e:
            print(f"[Recognizer] Warm-up failed: {e}")
            
    def get_embedding(self, face_image: np.ndarray) -> Optional[np.ndarray]:
        """
        Compute embedding for a face image.
        
        Args:
            face_image: Face image (already cropped and aligned)
            
        Returns:
            Embedding vector or None if failed
        """
        try:
            result = DeepFace.represent(
                face_image,
                model_name=self.model_name,
                enforce_detection=False,
                detector_backend="skip"  # Face already extracted
            )
            
            if result and len(result) > 0:
                return np.array(result[0]["embedding"])
                
        except Exception as e:
            print(f"[Recognizer] Embedding error: {e}")
            
        return None
        
    def recognize(
        self,
        face: DetectedFace,
        gallery: Dict[str, Dict[str, Any]]
    ) -> RecognitionResult:
        """
        Recognize a face against the gallery.
        
        Args:
            face: DetectedFace object
            gallery: Dict of {person_id: {"name": str, "embedding": np.ndarray}}
            
        Returns:
            RecognitionResult with match info
        """
        start_time = time.time()
        
        # Compute embedding
        embedding = self.get_embedding(face.face_image)
        
        if embedding is None:
            return RecognitionResult(
                face=face,
                is_known=False,
                recognition_time=time.time() - start_time
            )
            
        # Find best match
        best_match = None
        best_distance = float("inf")
        
        for person_id, person_data in gallery.items():
            gallery_embedding = person_data.get("embedding")
            if gallery_embedding is None:
                continue
                
            distance = self._compute_distance(embedding, gallery_embedding)
            
            if distance < best_distance:
                best_distance = distance
                best_match = (person_id, person_data.get("name", "Unknown"))
                
        recognition_time = time.time() - start_time
        
        # Check if match is within threshold
        if best_match and best_distance <= self.threshold:
            return RecognitionResult(
                face=face,
                is_known=True,
                person_id=best_match[0],
                person_name=best_match[1],
                confidence=1.0 - best_distance,
                distance=best_distance,
                embedding=embedding,
                recognition_time=recognition_time
            )
        else:
            return RecognitionResult(
                face=face,
                is_known=False,
                distance=best_distance if best_match else 1.0,
                embedding=embedding,
                recognition_time=recognition_time
            )
            
    def recognize_batch(
        self,
        faces: List[DetectedFace],
        gallery: Dict[str, Dict[str, Any]]
    ) -> List[RecognitionResult]:
        """
        Recognize multiple faces.
        
        Args:
            faces: List of DetectedFace objects
            gallery: Gallery dict
            
        Returns:
            List of RecognitionResult
        """
        return [self.recognize(face, gallery) for face in faces]
        
    def _compute_distance(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray
    ) -> float:
        """
        Compute distance between two embeddings.
        
        Args:
            embedding1: First embedding
            embedding2: Second embedding
            
        Returns:
            Distance value (lower = more similar)
        """
        if self.distance_metric == "cosine":
            # Cosine distance: 1 - cosine_similarity
            dot = np.dot(embedding1, embedding2)
            norm1 = np.linalg.norm(embedding1)
            norm2 = np.linalg.norm(embedding2)
            if norm1 == 0 or norm2 == 0:
                return 1.0
            return 1.0 - (dot / (norm1 * norm2))
            
        elif self.distance_metric == "euclidean":
            return np.linalg.norm(embedding1 - embedding2)
            
        elif self.distance_metric == "euclidean_l2":
            # L2 normalized euclidean
            e1 = embedding1 / np.linalg.norm(embedding1)
            e2 = embedding2 / np.linalg.norm(embedding2)
            return np.linalg.norm(e1 - e2)
            
        return 1.0
