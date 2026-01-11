import React, { useMemo } from 'react';

/**
 * Live Events Timeline Component
 * Shows real-time face detection/recognition events
 */
export function LiveEvents({ events }) {
    const formatTime = (timestamp) => {
        const date = new Date(timestamp * 1000);
        return date.toLocaleTimeString('vi-VN', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false
        });
    };

    const getEventTypeLabel = (type) => {
        switch (type) {
            case 'unknown_alert': return 'UNKNOWN ALERT';
            case 'known_person': return 'KNOWN PERSON';
            case 'unknown_confirmed': return 'UNKNOWN CONFIRMED';
            default: return type.toUpperCase();
        }
    };

    const isUnknown = (type) => {
        return type === 'unknown_alert' || type === 'unknown_confirmed';
    };

    return (
        <div className="card events-section">
            <div className="card-header">
                <h2 className="card-title">📡 Live Events</h2>
                <span className="text-muted" style={{ fontSize: '0.875rem' }}>
                    {events.length} events
                </span>
            </div>

            <div className="events-list">
                {events.length === 0 ? (
                    <div style={{
                        textAlign: 'center',
                        padding: '2rem',
                        color: 'var(--text-muted)'
                    }}>
                        Waiting for events...
                    </div>
                ) : (
                    events.map((event, index) => (
                        <div
                            key={event.id || index}
                            className={`event-item ${isUnknown(event.event_type) ? 'unknown' : 'known'}`}
                        >
                            {event.snapshot && (
                                <img
                                    src={`data:image/jpeg;base64,${event.snapshot}`}
                                    alt="Face snapshot"
                                    className="event-snapshot"
                                />
                            )}

                            <div className="event-info">
                                <span className={`event-type ${isUnknown(event.event_type) ? 'unknown' : 'known'}`}>
                                    {getEventTypeLabel(event.event_type)}
                                </span>

                                {event.person_name && (
                                    <span className="event-name">
                                        👤 {event.person_name}
                                    </span>
                                )}

                                <div className="event-meta">
                                    <span>🕐 {formatTime(event.timestamp)}</span>
                                    <span>⚡ {event.total_latency_ms?.toFixed(0) || '--'}ms</span>
                                    {event.recognition_confidence > 0 && (
                                        <span>🎯 {(event.recognition_confidence * 100).toFixed(0)}%</span>
                                    )}
                                </div>
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
}
