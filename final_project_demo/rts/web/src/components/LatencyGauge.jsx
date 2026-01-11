import React from 'react';

/**
 * Latency Gauge Component
 * Visual gauge showing p50/p95/p99 latencies with target indicator
 */
export function LatencyGauge({ label, p50, p95, p99, target }) {
    // Calculate percentage of target (capped at 200%)
    const p99Pct = Math.min((p99 / target) * 100, 200);
    const p95Pct = Math.min((p95 / target) * 100, 200);
    const p50Pct = Math.min((p50 / target) * 100, 200);

    // Determine status color
    const getStatus = (value) => {
        if (value <= target * 0.5) return 'excellent';
        if (value <= target) return 'good';
        if (value <= target * 1.5) return 'warning';
        return 'critical';
    };

    const status = getStatus(p99);

    return (
        <div className="latency-gauge">
            <div className="gauge-header">
                <span className="gauge-label">{label}</span>
                <span className={`gauge-status ${status}`}>
                    {status === 'excellent' ? '✓✓' :
                        status === 'good' ? '✓' :
                            status === 'warning' ? '!' : '✕'}
                </span>
            </div>

            <div className="gauge-bars">
                {/* P99 Bar */}
                <div className="gauge-bar-container">
                    <div className="gauge-bar-label">P99</div>
                    <div className="gauge-bar-track">
                        <div
                            className={`gauge-bar-fill ${status}`}
                            style={{ width: `${Math.min(p99Pct, 100)}%` }}
                        />
                        <div className="gauge-target-line" style={{ left: '50%' }} />
                    </div>
                    <div className="gauge-bar-value">{p99.toFixed(0)}ms</div>
                </div>

                {/* P95 Bar */}
                <div className="gauge-bar-container">
                    <div className="gauge-bar-label">P95</div>
                    <div className="gauge-bar-track">
                        <div
                            className={`gauge-bar-fill ${getStatus(p95)}`}
                            style={{ width: `${Math.min(p95Pct, 100)}%` }}
                        />
                    </div>
                    <div className="gauge-bar-value">{p95.toFixed(0)}ms</div>
                </div>

                {/* P50 Bar */}
                <div className="gauge-bar-container">
                    <div className="gauge-bar-label">P50</div>
                    <div className="gauge-bar-track">
                        <div
                            className={`gauge-bar-fill ${getStatus(p50)}`}
                            style={{ width: `${Math.min(p50Pct, 100)}%` }}
                        />
                    </div>
                    <div className="gauge-bar-value">{p50.toFixed(0)}ms</div>
                </div>
            </div>

            <div className="gauge-footer">
                <span>Target: {target}ms</span>
            </div>
        </div>
    );
}
