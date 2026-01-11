import React, { useState, useEffect } from 'react';
import {
    LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
    ResponsiveContainer, Legend
} from 'recharts';

/**
 * Latency Chart Component
 * Shows p50/p95/p99 latency over time
 */
export function LatencyChart({ events }) {
    const [chartData, setChartData] = useState([]);

    useEffect(() => {
        // Group events by time buckets and calculate percentiles
        const bucketSize = 5; // 5 second buckets
        const buckets = new Map();

        events.forEach(event => {
            if (event.total_latency_ms > 0) {
                const bucketTime = Math.floor(event.timestamp / bucketSize) * bucketSize;
                if (!buckets.has(bucketTime)) {
                    buckets.set(bucketTime, []);
                }
                buckets.get(bucketTime).push(event.total_latency_ms);
            }
        });

        const data = Array.from(buckets.entries())
            .sort((a, b) => a[0] - b[0])
            .slice(-20) // Last 20 buckets
            .map(([time, latencies]) => {
                latencies.sort((a, b) => a - b);
                const n = latencies.length;
                return {
                    time: new Date(time * 1000).toLocaleTimeString('vi-VN', {
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                        hour12: false
                    }),
                    p50: latencies[Math.floor(n * 0.5)] || 0,
                    p95: latencies[Math.floor(n * 0.95)] || 0,
                    p99: latencies[Math.floor(n * 0.99)] || 0
                };
            });

        setChartData(data);
    }, [events]);

    return (
        <div className="card">
            <div className="card-header">
                <h2 className="card-title">📊 Latency (ms)</h2>
            </div>

            <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#2a2a3a" />
                        <XAxis
                            dataKey="time"
                            stroke="#606070"
                            tick={{ fontSize: 11 }}
                        />
                        <YAxis
                            stroke="#606070"
                            tick={{ fontSize: 11 }}
                            domain={[0, 'auto']}
                        />
                        <Tooltip
                            contentStyle={{
                                background: '#1a1a24',
                                border: '1px solid #2a2a3a',
                                borderRadius: '8px'
                            }}
                        />
                        <Legend />
                        <Line
                            type="monotone"
                            dataKey="p50"
                            stroke="#22c55e"
                            strokeWidth={2}
                            dot={false}
                            name="P50"
                        />
                        <Line
                            type="monotone"
                            dataKey="p95"
                            stroke="#f59e0b"
                            strokeWidth={2}
                            dot={false}
                            name="P95"
                        />
                        <Line
                            type="monotone"
                            dataKey="p99"
                            stroke="#ef4444"
                            strokeWidth={2}
                            dot={false}
                            name="P99"
                        />
                    </LineChart>
                </ResponsiveContainer>
            </div>
        </div>
    );
}
