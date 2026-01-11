import React, { useState, useEffect } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import { LiveEvents } from './components/LiveEvents';
import { LatencyChart } from './components/LatencyChart';
import { PersonManager } from './components/PersonManager';
import { VideoStream } from './components/VideoStream';
import { RealtimeMetrics } from './components/RealtimeMetrics';
import { LatencyGauge } from './components/LatencyGauge';
import { EventDistribution } from './components/EventDistribution';

function App() {
    const { isConnected, events, lastEvent } = useWebSocket();
    const [metrics, setMetrics] = useState(null);
    const [activeTab, setActiveTab] = useState('realtime');

    // Fetch metrics periodically
    useEffect(() => {
        const fetchData = async () => {
            try {
                const metricsRes = await fetch('/api/metrics');
                if (metricsRes.ok) {
                    const data = await metricsRes.json();
                    setMetrics(data);
                }
            } catch (err) {
                console.error('Failed to fetch data:', err);
            }
        };

        fetchData();
        const interval = setInterval(fetchData, 2000);
        return () => clearInterval(interval);
    }, []);

    const tabs = [
        { id: 'realtime', label: '⚡ Real-time', icon: '⚡' },
        { id: 'events', label: '📋 Events', icon: '📋' },
        { id: 'video', label: '📹 Video', icon: '📹' },
        { id: 'persons', label: '👤 Persons', icon: '👤' }
    ];

    return (
        <div className="app">
            {/* Header */}
            <header className="header">
                <div className="header-content">
                    <h1 className="logo">
                        <span className="logo-icon">🎯</span>
                        Real-Time Face Recognition
                    </h1>
                    <div className="header-status">
                        <span className={`status-badge ${isConnected ? 'connected' : 'disconnected'}`}>
                            {isConnected ? '● Live' : '○ Offline'}
                        </span>
                        {metrics && (
                            <span className="uptime">
                                Uptime: {Math.floor(metrics.uptime_seconds / 60)}m
                            </span>
                        )}
                    </div>
                </div>
            </header>

            <main className="main-content">
                {/* Navigation Tabs */}
                <nav className="tab-nav">
                    {tabs.map(tab => (
                        <button
                            key={tab.id}
                            className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                            onClick={() => setActiveTab(tab.id)}
                        >
                            {tab.label}
                        </button>
                    ))}
                </nav>

                {/* Tab Content */}
                <div className="tab-content">
                    {activeTab === 'realtime' && (
                        <RealtimeMetrics
                            metrics={metrics}
                            events={events}
                            lastEvent={lastEvent}
                        />
                    )}
                    {activeTab === 'events' && <LiveEvents events={events} />}
                    {activeTab === 'video' && <VideoStream />}
                    {activeTab === 'persons' && <PersonManager />}
                </div>
            </main>
        </div>
    );
}

export default App;
