import React, { useState, useEffect } from 'react';

/**
 * Video Stream Component
 * Displays live camera feed via WebRTC from MediaMTX
 */
export function VideoStream() {
    const [streamStatus, setStreamStatus] = useState('loading');

    const webrtcUrl = 'http://localhost:8889';
    const hlsUrl = 'http://localhost:8888';

    // Check if stream is available
    useEffect(() => {
        const checkStream = async () => {
            try {
                // Try to fetch HLS playlist as indicator
                const response = await fetch(`${hlsUrl}/camera/index.m3u8`, {
                    method: 'HEAD',
                    mode: 'no-cors'
                });
                setStreamStatus('live');
            } catch {
                setStreamStatus('waiting');
            }
        };

        // Initial check after delay
        const timeout = setTimeout(checkStream, 2000);
        const interval = setInterval(checkStream, 5000);

        return () => {
            clearTimeout(timeout);
            clearInterval(interval);
        };
    }, []);

    return (
        <div className="card">
            <div className="card-header">
                <h2 className="card-title">📹 Live Camera</h2>
                <span style={{
                    fontSize: '0.75rem',
                    padding: '0.25rem 0.5rem',
                    borderRadius: '4px',
                    background: streamStatus === 'live' ? 'var(--success)' : 'var(--warning)',
                    color: 'white'
                }}>
                    {streamStatus === 'live' ? '● LIVE' : '◌ Connecting...'}
                </span>
            </div>

            <div style={{
                background: 'var(--bg-secondary)',
                borderRadius: 'var(--border-radius-sm)',
                overflow: 'hidden',
                aspectRatio: '4/3'
            }}>
                {/* Embed MediaMTX WebRTC player */}
                <iframe
                    src={`${webrtcUrl}/camera/`}
                    style={{
                        width: '100%',
                        height: '100%',
                        border: 'none'
                    }}
                    allow="autoplay"
                    title="Camera Stream"
                />
            </div>

            <div style={{
                marginTop: '0.75rem',
                fontSize: '0.75rem',
                color: 'var(--text-muted)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center'
            }}>
                <span>MediaMTX WebRTC</span>
                <div style={{ display: 'flex', gap: '1rem' }}>
                    <a
                        href={`${webrtcUrl}/camera/`}
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{ color: 'var(--accent-primary)' }}
                    >
                        WebRTC ↗
                    </a>
                    <a
                        href={`${hlsUrl}/camera/`}
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{ color: 'var(--accent-primary)' }}
                    >
                        HLS ↗
                    </a>
                </div>
            </div>
        </div>
    );
}
