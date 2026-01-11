import React, { useMemo } from 'react';
import { LatencyChart } from './LatencyChart';
import { LatencyGauge } from './LatencyGauge';
import { EventDistribution } from './EventDistribution';

/**
 * Real-time Metrics Dashboard
 * Shows comprehensive real-time system metrics and visualizations
 */
export function RealtimeMetrics({ metrics, events, lastEvent }) {
    // Calculate real-time stats
    const realtimeStats = useMemo(() => {
        if (!metrics) return null;

        const { counters, detection_latency, total_latency, fps, uptime_seconds } = metrics;

        // Events in last minute
        const now = Date.now() / 1000;
        const lastMinuteEvents = events.filter(e => e.timestamp > now - 60).length;

        // Recognition rate
        const totalProcessed = counters.known_persons + counters.unknown_confirmed;
        const recognitionRate = totalProcessed > 0
            ? ((counters.known_persons / totalProcessed) * 100).toFixed(1)
            : 0;

        return {
            fps: fps,
            eventsPerMinute: lastMinuteEvents,
            totalEvents: counters.events_received,
            unknownAlerts: counters.unknown_alerts,
            knownPersons: counters.known_persons,
            unknownConfirmed: counters.unknown_confirmed,
            recognitionRate,
            detectionP50: detection_latency.p50,
            detectionP95: detection_latency.p95,
            detectionP99: detection_latency.p99,
            totalP50: total_latency.p50,
            totalP95: total_latency.p95,
            totalP99: total_latency.p99,
            uptime: Math.floor(uptime_seconds / 60)
        };
    }, [metrics, events]);

    if (!realtimeStats) {
        return (
            <div className="loading-state">
                <div className="spinner"></div>
                <p>Loading metrics...</p>
            </div>
        );
    }

    return (
        <div className="realtime-dashboard">
            {/* Hero Stats Row */}
            <div className="hero-stats">
                <div className="hero-stat primary">
                    <div className="hero-value">{realtimeStats.totalP95.toFixed(0)}</div>
                    <div className="hero-label">Total Latency P95</div>
                    <div className="hero-unit">milliseconds</div>
                </div>
                <div className="hero-stat success">
                    <div className="hero-value">{realtimeStats.fps.toFixed(1)}</div>
                    <div className="hero-label">Processing Rate</div>
                    <div className="hero-unit">detections/sec</div>
                </div>
                <div className="hero-stat info">
                    <div className="hero-value">{realtimeStats.recognitionRate}%</div>
                    <div className="hero-label">Recognition Rate</div>
                    <div className="hero-unit">known faces</div>
                </div>
            </div>

            {/* Latency Gauges */}
            <div className="metrics-section">
                <h3 className="section-title">⏱️ Latency Performance</h3>
                <div className="gauge-row">
                    <LatencyGauge
                        label="Detection"
                        p50={realtimeStats.detectionP50}
                        p95={realtimeStats.detectionP95}
                        p99={realtimeStats.detectionP99}
                        target={200}
                    />
                    <LatencyGauge
                        label="End-to-End"
                        p50={realtimeStats.totalP50}
                        p95={realtimeStats.totalP95}
                        p99={realtimeStats.totalP99}
                        target={500}
                    />
                </div>
            </div>

            {/* Event Distribution */}
            <div className="metrics-section">
                <h3 className="section-title">📊 Event Distribution</h3>
                <EventDistribution
                    unknownAlerts={realtimeStats.unknownAlerts}
                    knownPersons={realtimeStats.knownPersons}
                    unknownConfirmed={realtimeStats.unknownConfirmed}
                />
            </div>

            {/* Latency Timeline */}
            <div className="metrics-section">
                <h3 className="section-title">📈 Latency Timeline</h3>
                <LatencyChart events={events} />
            </div>

            {/* Live Event Feed */}
            {lastEvent && (
                <div className="metrics-section">
                    <h3 className="section-title">🔴 Last Detection</h3>
                    <div className="last-event-card">
                        <div className="event-type-badge" data-type={lastEvent.event_type}>
                            {lastEvent.event_type === 'known_person' ? '✓ Known' :
                                lastEvent.event_type === 'unknown_alert' ? '⚠ Alert' : '? Unknown'}
                        </div>
                        {lastEvent.person_name && (
                            <div className="event-person">{lastEvent.person_name}</div>
                        )}
                        <div className="event-latency">
                            {lastEvent.total_latency_ms?.toFixed(0)}ms
                        </div>
                        {lastEvent.snapshot && (
                            <img
                                src={`data:image/jpeg;base64,${lastEvent.snapshot}`}
                                alt="Detection"
                                className="event-snapshot"
                            />
                        )}
                    </div>
                </div>
            )}

            {/* Stats Grid */}
            <div className="stats-grid">
                <div className="stat-card">
                    <div className="stat-value">{realtimeStats.totalEvents}</div>
                    <div className="stat-label">Total Events</div>
                </div>
                <div className="stat-card">
                    <div className="stat-value">{realtimeStats.unknownAlerts}</div>
                    <div className="stat-label">Fast-Path Alerts</div>
                </div>
                <div className="stat-card">
                    <div className="stat-value">{realtimeStats.knownPersons}</div>
                    <div className="stat-label">Recognized</div>
                </div>
                <div className="stat-card">
                    <div className="stat-value">{realtimeStats.eventsPerMinute}</div>
                    <div className="stat-label">Events/min</div>
                </div>
            </div>
        </div>
    );
}
