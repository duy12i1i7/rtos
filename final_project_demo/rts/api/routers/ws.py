"""
WebSocket Router - Real-time event streaming
"""
import asyncio
import json
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from routers.events import add_event_listener, remove_event_listener

router = APIRouter(tags=["websocket"])

# Connected clients
connected_clients: Set[WebSocket] = set()


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    """
    WebSocket endpoint for real-time event streaming.
    Clients receive all face detection/recognition events as they happen.
    """
    await websocket.accept()
    connected_clients.add(websocket)
    
    print(f"[WS] Client connected. Total: {len(connected_clients)}")
    
    # Create callback for event broadcasts
    async def on_event(event: dict):
        try:
            await websocket.send_json({
                "type": "face_event",
                "data": event
            })
        except Exception as e:
            print(f"[WS] Send error: {e}")
            
    # Register listener
    add_event_listener(on_event)
    
    try:
        # Send initial connection message
        await websocket.send_json({
            "type": "connected",
            "data": {"message": "Connected to event stream"}
        })
        
        # Keep connection alive and handle client messages
        while True:
            try:
                # Wait for client messages (heartbeat, commands, etc.)
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=30.0
                )
                
                # Handle ping/pong for connection keepalive
                if data == "ping":
                    await websocket.send_text("pong")
                    
            except asyncio.TimeoutError:
                # Send heartbeat
                try:
                    await websocket.send_json({"type": "heartbeat"})
                except:
                    break
                    
    except WebSocketDisconnect:
        print("[WS] Client disconnected")
    except Exception as e:
        print(f"[WS] Error: {e}")
    finally:
        # Cleanup
        remove_event_listener(on_event)
        connected_clients.discard(websocket)
        print(f"[WS] Client removed. Total: {len(connected_clients)}")


@router.get("/ws/status")
async def websocket_status():
    """Get WebSocket connection status"""
    return {
        "connected_clients": len(connected_clients)
    }
