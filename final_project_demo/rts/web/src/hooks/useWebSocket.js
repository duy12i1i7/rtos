import { useState, useEffect, useRef, useCallback } from 'react';

/**
 * Custom hook for WebSocket connection to event stream
 * Handles auto-reconnection, heartbeat, and initial data fetch
 */
export function useWebSocket(url) {
    const [isConnected, setIsConnected] = useState(false);
    const [events, setEvents] = useState([]);
    const [lastEvent, setLastEvent] = useState(null);
    const wsRef = useRef(null);
    const reconnectTimeoutRef = useRef(null);
    const heartbeatRef = useRef(null);

    // Fetch persisted events on mount
    useEffect(() => {
        const fetchPersistedEvents = async () => {
            try {
                const response = await fetch('/api/events?limit=100');
                if (response.ok) {
                    const data = await response.json();
                    // Transform to match WebSocket event format
                    const persistedEvents = data.events.map(e => ({
                        ...e,
                        receivedAt: new Date(e.created_at).getTime()
                    }));
                    setEvents(persistedEvents);
                }
            } catch (err) {
                console.error('[Events] Failed to fetch persisted events:', err);
            }
        };

        fetchPersistedEvents();
    }, []);

    const connect = useCallback(() => {
        try {
            const wsUrl = url || `ws://${window.location.hostname}:8000/ws/events`;
            wsRef.current = new WebSocket(wsUrl);

            wsRef.current.onopen = () => {
                console.log('[WS] Connected');
                setIsConnected(true);

                // Start heartbeat
                heartbeatRef.current = setInterval(() => {
                    if (wsRef.current?.readyState === WebSocket.OPEN) {
                        wsRef.current.send('ping');
                    }
                }, 25000);
            };

            wsRef.current.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);

                    if (message.type === 'face_event') {
                        const newEvent = {
                            ...message.data,
                            receivedAt: Date.now()
                        };

                        setLastEvent(newEvent);
                        setEvents(prev => [newEvent, ...prev].slice(0, 100)); // Keep last 100
                    }
                } catch (e) {
                    // Ignore non-JSON messages (pong, etc.)
                }
            };

            wsRef.current.onclose = () => {
                console.log('[WS] Disconnected');
                setIsConnected(false);

                if (heartbeatRef.current) {
                    clearInterval(heartbeatRef.current);
                }

                // Auto-reconnect after 3 seconds
                reconnectTimeoutRef.current = setTimeout(connect, 3000);
            };

            wsRef.current.onerror = (error) => {
                console.error('[WS] Error:', error);
            };

        } catch (error) {
            console.error('[WS] Connection error:', error);
            reconnectTimeoutRef.current = setTimeout(connect, 3000);
        }
    }, [url]);

    useEffect(() => {
        connect();

        return () => {
            if (wsRef.current) {
                wsRef.current.close();
            }
            if (reconnectTimeoutRef.current) {
                clearTimeout(reconnectTimeoutRef.current);
            }
            if (heartbeatRef.current) {
                clearInterval(heartbeatRef.current);
            }
        };
    }, [connect]);

    const clearEvents = useCallback(() => {
        setEvents([]);
        setLastEvent(null);
    }, []);

    return {
        isConnected,
        events,
        lastEvent,
        clearEvents
    };
}
