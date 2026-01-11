import React from 'react';

/**
 * Event Distribution Component
 * Shows pie chart-like visualization of event types
 */
export function EventDistribution({ unknownAlerts, knownPersons, unknownConfirmed }) {
    const total = unknownAlerts + knownPersons + unknownConfirmed;

    if (total === 0) {
        return (
            <div className="event-distribution empty">
                <p>No events yet</p>
            </div>
        );
    }

    const alertsPct = (unknownAlerts / total) * 100;
    const knownPct = (knownPersons / total) * 100;
    const unknownPct = (unknownConfirmed / total) * 100;

    return (
        <div className="event-distribution">
            {/* Stacked Bar */}
            <div className="distribution-bar">
                <div
                    className="bar-segment fast-path"
                    style={{ width: `${alertsPct}%` }}
                    title={`Fast-Path Alerts: ${unknownAlerts}`}
                />
                <div
                    className="bar-segment known"
                    style={{ width: `${knownPct}%` }}
                    title={`Known Persons: ${knownPersons}`}
                />
                <div
                    className="bar-segment unknown"
                    style={{ width: `${unknownPct}%` }}
                    title={`Unknown Confirmed: ${unknownConfirmed}`}
                />
            </div>

            {/* Legend */}
            <div className="distribution-legend">
                <div className="legend-item">
                    <span className="legend-color fast-path"></span>
                    <span className="legend-label">Fast-Path Alerts</span>
                    <span className="legend-value">{unknownAlerts} ({alertsPct.toFixed(1)}%)</span>
                </div>
                <div className="legend-item">
                    <span className="legend-color known"></span>
                    <span className="legend-label">Recognized</span>
                    <span className="legend-value">{knownPersons} ({knownPct.toFixed(1)}%)</span>
                </div>
                <div className="legend-item">
                    <span className="legend-color unknown"></span>
                    <span className="legend-label">Unknown Confirmed</span>
                    <span className="legend-value">{unknownConfirmed} ({unknownPct.toFixed(1)}%)</span>
                </div>
            </div>

            {/* Dual Path Explanation */}
            <div className="dual-path-info">
                <div className="path-box fast">
                    <div className="path-title">⚡ Fast Path</div>
                    <div className="path-desc">Immediate alert on face detection</div>
                    <div className="path-target">&lt; 200ms target</div>
                </div>
                <div className="path-arrow">→</div>
                <div className="path-box confirm">
                    <div className="path-title">🔍 Confirm Path</div>
                    <div className="path-desc">Full recognition process</div>
                    <div className="path-target">&lt; 1000ms target</div>
                </div>
            </div>
        </div>
    );
}
