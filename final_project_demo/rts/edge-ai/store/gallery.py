"""
Gallery Store using Redis
Manages face embeddings and person metadata
"""
import json
import time
from typing import Dict, List, Optional, Any
import numpy as np
import redis
from dataclasses import dataclass, asdict


@dataclass
class Person:
    """Person record in gallery"""
    id: str
    name: str
    embedding: Optional[np.ndarray] = None
    created_at: float = 0.0
    updated_at: float = 0.0
    metadata: Optional[Dict[str, Any]] = None


class GalleryStore:
    """
    Redis-based gallery store for face embeddings.
    Optimized for fast lookup during recognition.
    """
    
    GALLERY_KEY = "rts:gallery"
    PERSON_PREFIX = "rts:person:"
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0
    ):
        """
        Initialize Redis connection.
        
        Args:
            host: Redis host
            port: Redis port
            db: Redis database number
        """
        self.redis = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=False  # We need bytes for embeddings
        )
        
        # Local cache for fast access
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_loaded = False
        
    def connect(self) -> bool:
        """Test Redis connection"""
        try:
            self.redis.ping()
            print("[Gallery] Connected to Redis")
            return True
        except redis.ConnectionError as e:
            print(f"[Gallery] Redis connection failed: {e}")
            return False
            
    def load_gallery(self) -> Dict[str, Dict[str, Any]]:
        """
        Load all persons from Redis into local cache.
        Returns dict suitable for recognizer.
        """
        self._cache = {}
        
        try:
            # Get all person IDs
            person_ids = self.redis.smembers(self.GALLERY_KEY)
            
            for pid_bytes in person_ids:
                person_id = pid_bytes.decode() if isinstance(pid_bytes, bytes) else pid_bytes
                person_data = self._load_person(person_id)
                
                if person_data:
                    self._cache[person_id] = person_data
                    
            self._cache_loaded = True
            print(f"[Gallery] Loaded {len(self._cache)} persons")
            
        except Exception as e:
            print(f"[Gallery] Failed to load gallery: {e}")
            
        return self._cache
        
    def get_gallery(self) -> Dict[str, Dict[str, Any]]:
        """
        Get gallery dict for recognition.
        Uses cached version if available, reloads periodically.
        """
        if not self._cache_loaded:
            return self.load_gallery()
            
        # Check if we need to reload (every 30 seconds)
        current_time = time.time()
        if not hasattr(self, '_last_reload') or current_time - self._last_reload > 30:
            self._last_reload = current_time
            # Check if gallery count changed
            try:
                current_count = self.redis.scard(self.GALLERY_KEY)
                if current_count != len(self._cache):
                    print(f"[Gallery] Reloading (count changed: {len(self._cache)} -> {current_count})")
                    return self.load_gallery()
            except:
                pass
                
        return self._cache
        
    def add_person(
        self,
        person_id: str,
        name: str,
        embedding: np.ndarray,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a person to the gallery.
        
        Args:
            person_id: Unique person ID
            name: Person name
            embedding: Face embedding vector
            metadata: Optional metadata
            
        Returns:
            True if successful
        """
        try:
            now = time.time()
            key = f"{self.PERSON_PREFIX}{person_id}"
            
            # Store person data
            data = {
                "id": person_id,
                "name": name,
                "embedding": embedding.tobytes(),
                "embedding_shape": json.dumps(embedding.shape),
                "created_at": now,
                "updated_at": now,
                "metadata": json.dumps(metadata or {})
            }
            
            self.redis.hset(key, mapping=data)
            self.redis.sadd(self.GALLERY_KEY, person_id)
            
            # Update local cache
            self._cache[person_id] = {
                "name": name,
                "embedding": embedding,
                "metadata": metadata or {}
            }
            
            print(f"[Gallery] Added person: {name} ({person_id})")
            return True
            
        except Exception as e:
            print(f"[Gallery] Failed to add person: {e}")
            return False
            
    def remove_person(self, person_id: str) -> bool:
        """
        Remove a person from the gallery.
        
        Args:
            person_id: Person ID to remove
            
        Returns:
            True if successful
        """
        try:
            key = f"{self.PERSON_PREFIX}{person_id}"
            self.redis.delete(key)
            self.redis.srem(self.GALLERY_KEY, person_id)
            
            # Update cache
            if person_id in self._cache:
                del self._cache[person_id]
                
            print(f"[Gallery] Removed person: {person_id}")
            return True
            
        except Exception as e:
            print(f"[Gallery] Failed to remove person: {e}")
            return False
            
    def get_person(self, person_id: str) -> Optional[Dict[str, Any]]:
        """Get person data by ID"""
        if person_id in self._cache:
            return self._cache[person_id]
        return self._load_person(person_id)
        
    def list_persons(self) -> List[Dict[str, Any]]:
        """List all persons (without embeddings for API response)"""
        persons = []
        
        try:
            person_ids = self.redis.smembers(self.GALLERY_KEY)
            
            for pid_bytes in person_ids:
                person_id = pid_bytes.decode() if isinstance(pid_bytes, bytes) else pid_bytes
                key = f"{self.PERSON_PREFIX}{person_id}"
                
                data = self.redis.hgetall(key)
                if data:
                    persons.append({
                        "id": person_id,
                        "name": data.get(b"name", b"").decode(),
                        "created_at": float(data.get(b"created_at", 0)),
                        "metadata": json.loads(data.get(b"metadata", b"{}").decode())
                    })
                    
        except Exception as e:
            print(f"[Gallery] Failed to list persons: {e}")
            
        return persons
        
    def _load_person(self, person_id: str) -> Optional[Dict[str, Any]]:
        """Load single person from Redis"""
        try:
            key = f"{self.PERSON_PREFIX}{person_id}"
            data = self.redis.hgetall(key)
            
            if not data:
                return None
                
            # Reconstruct embedding
            embedding_bytes = data.get(b"embedding")
            embedding_shape = json.loads(data.get(b"embedding_shape", b"[]").decode())
            
            if embedding_bytes and embedding_shape:
                embedding = np.frombuffer(embedding_bytes, dtype=np.float32)
                embedding = embedding.reshape(embedding_shape)
            else:
                embedding = None
                
            return {
                "name": data.get(b"name", b"").decode(),
                "embedding": embedding,
                "metadata": json.loads(data.get(b"metadata", b"{}").decode())
            }
            
        except Exception as e:
            print(f"[Gallery] Failed to load person {person_id}: {e}")
            return None
            
    def update_embedding(
        self,
        person_id: str,
        embedding: np.ndarray
    ) -> bool:
        """Update person's embedding"""
        try:
            key = f"{self.PERSON_PREFIX}{person_id}"
            
            if not self.redis.exists(key):
                return False
                
            self.redis.hset(key, mapping={
                "embedding": embedding.tobytes(),
                "embedding_shape": json.dumps(embedding.shape),
                "updated_at": time.time()
            })
            
            # Update cache
            if person_id in self._cache:
                self._cache[person_id]["embedding"] = embedding
                
            return True
            
        except Exception as e:
            print(f"[Gallery] Failed to update embedding: {e}")
            return False
