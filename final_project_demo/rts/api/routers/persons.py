"""
Persons Router - Manage known persons (enrollment)
"""
import os
import uuid
import time
import json
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from PIL import Image
import numpy as np
import redis
import io

from models.schemas import PersonCreate, PersonResponse, PersonList

router = APIRouter(prefix="/api/persons", tags=["persons"])

# Redis connection
def get_redis():
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", 6379))
    return redis.Redis(host=host, port=port, decode_responses=False)

GALLERY_KEY = "rts:gallery"
PERSON_PREFIX = "rts:person:"
UPLOADS_DIR = "/app/uploads"


@router.get("", response_model=PersonList)
async def list_persons():
    """List all enrolled persons"""
    r = get_redis()
    persons = []
    
    try:
        person_ids = r.smembers(GALLERY_KEY)
        
        for pid_bytes in person_ids:
            person_id = pid_bytes.decode() if isinstance(pid_bytes, bytes) else pid_bytes
            key = f"{PERSON_PREFIX}{person_id}"
            
            data = r.hgetall(key)
            if data:
                has_embedding = b"embedding" in data and len(data[b"embedding"]) > 0
                persons.append(PersonResponse(
                    id=person_id,
                    name=data.get(b"name", b"").decode(),
                    created_at=float(data.get(b"created_at", 0)),
                    updated_at=float(data.get(b"updated_at", 0)) if b"updated_at" in data else None,
                    metadata=json.loads(data.get(b"metadata", b"{}").decode()),
                    has_embedding=has_embedding
                ))
                
    except redis.ConnectionError:
        raise HTTPException(status_code=503, detail="Redis unavailable")
        
    return PersonList(persons=persons, total=len(persons))


@router.post("", response_model=PersonResponse)
async def create_person(
    name: str = Form(...),
    metadata: Optional[str] = Form(None),
    image: UploadFile = File(...)
):
    """
    Enroll a new person with their face image.
    Computes embedding using DeepFace.
    """
    r = get_redis()
    
    # Validate image
    if not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
        
    try:
        # Read and process image
        contents = await image.read()
        pil_image = Image.open(io.BytesIO(contents))
        
        # Convert to numpy array (RGB)
        img_array = np.array(pil_image.convert("RGB"))
        
        # Compute embedding using DeepFace
        from deepface import DeepFace
        
        result = DeepFace.represent(
            img_array,
            model_name="ArcFace",
            enforce_detection=True,
            detector_backend="retinaface"
        )
        
        if not result or len(result) == 0:
            raise HTTPException(status_code=400, detail="No face detected in image")
            
        embedding = np.array(result[0]["embedding"], dtype=np.float32)
        
        # Generate ID and save
        person_id = str(uuid.uuid4())[:8]
        now = time.time()
        
        # Parse metadata
        meta_dict = json.loads(metadata) if metadata else {}
        
        # Save to Redis
        key = f"{PERSON_PREFIX}{person_id}"
        data = {
            "id": person_id,
            "name": name,
            "embedding": embedding.tobytes(),
            "embedding_shape": json.dumps(list(embedding.shape)),
            "created_at": now,
            "updated_at": now,
            "metadata": json.dumps(meta_dict)
        }
        
        r.hset(key, mapping=data)
        r.sadd(GALLERY_KEY, person_id)
        
        # Save original image
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        image_path = os.path.join(UPLOADS_DIR, f"{person_id}.jpg")
        pil_image.save(image_path, "JPEG")
        
        return PersonResponse(
            id=person_id,
            name=name,
            created_at=now,
            updated_at=now,
            metadata=meta_dict,
            has_embedding=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to enroll person: {str(e)}")


@router.get("/{person_id}", response_model=PersonResponse)
async def get_person(person_id: str):
    """Get person by ID"""
    r = get_redis()
    
    key = f"{PERSON_PREFIX}{person_id}"
    data = r.hgetall(key)
    
    if not data:
        raise HTTPException(status_code=404, detail="Person not found")
        
    has_embedding = b"embedding" in data and len(data[b"embedding"]) > 0
    
    return PersonResponse(
        id=person_id,
        name=data.get(b"name", b"").decode(),
        created_at=float(data.get(b"created_at", 0)),
        updated_at=float(data.get(b"updated_at", 0)) if b"updated_at" in data else None,
        metadata=json.loads(data.get(b"metadata", b"{}").decode()),
        has_embedding=has_embedding
    )


@router.delete("/{person_id}")
async def delete_person(person_id: str):
    """Delete a person from the gallery"""
    r = get_redis()
    
    key = f"{PERSON_PREFIX}{person_id}"
    
    if not r.exists(key):
        raise HTTPException(status_code=404, detail="Person not found")
        
    r.delete(key)
    r.srem(GALLERY_KEY, person_id)
    
    # Remove uploaded image
    image_path = os.path.join(UPLOADS_DIR, f"{person_id}.jpg")
    if os.path.exists(image_path):
        os.remove(image_path)
        
    return {"status": "deleted", "id": person_id}


@router.put("/{person_id}", response_model=PersonResponse)
async def update_person(
    person_id: str,
    name: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None)
):
    """Update person's name, metadata, or face image"""
    r = get_redis()
    
    key = f"{PERSON_PREFIX}{person_id}"
    
    if not r.exists(key):
        raise HTTPException(status_code=404, detail="Person not found")
        
    updates = {"updated_at": time.time()}
    
    if name:
        updates["name"] = name
        
    if metadata:
        updates["metadata"] = metadata
        
    # Update embedding if new image provided
    if image and image.content_type.startswith("image/"):
        try:
            contents = await image.read()
            pil_image = Image.open(io.BytesIO(contents))
            img_array = np.array(pil_image.convert("RGB"))
            
            from deepface import DeepFace
            result = DeepFace.represent(
                img_array,
                model_name="ArcFace",
                enforce_detection=True,
                detector_backend="retinaface"
            )
            
            if result and len(result) > 0:
                embedding = np.array(result[0]["embedding"], dtype=np.float32)
                updates["embedding"] = embedding.tobytes()
                updates["embedding_shape"] = json.dumps(list(embedding.shape))
                
                # Save new image
                image_path = os.path.join(UPLOADS_DIR, f"{person_id}.jpg")
                pil_image.save(image_path, "JPEG")
                
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to process image: {str(e)}")
            
    r.hset(key, mapping=updates)
    
    # Get updated data
    return await get_person(person_id)
