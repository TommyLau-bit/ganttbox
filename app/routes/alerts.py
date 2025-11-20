from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import HTMLResponse
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_
from typing import Optional
from ..storage.models import Alert, get_session
from ..services.performance_tracker import calculate_performance_metrics

router = APIRouter()


@router.get("/", response_model=list[dict])
def list_alerts(
    limit: int = Query(50, ge=1, le=1000),
    direction: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
) -> list[dict]:
    """List alerts with optional filtering"""
    with get_session() as session:
        query = session.query(Alert)
        
        # Apply filters
        if direction:
            query = query.filter(Alert.direction == direction.lower())
        if outcome:
            query = query.filter(Alert.outcome == outcome.lower())
        if start_date:
            try:
                start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
                query = query.filter(Alert.created_at >= start)
            except ValueError:
                pass
        if end_date:
            try:
                end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                query = query.filter(Alert.created_at <= end)
            except ValueError:
                pass
        
        rows = query.order_by(Alert.created_at.desc()).limit(limit).all()
        return [row.to_dict() for row in rows]


@router.get("/stats")
async def get_alert_stats() -> dict:
    """Get performance statistics for alerts"""
    # Use the performance tracker for consistent calculations
    metrics = await calculate_performance_metrics()
    
    with get_session() as session:
        # Get additional stats
        open_alerts = session.query(func.count(Alert.id)).filter(
            or_(Alert.outcome.is_(None), Alert.outcome == "open")
        ).scalar() or 0
        long_count = session.query(func.count(Alert.id)).filter(Alert.direction == "long").scalar() or 0
        short_count = session.query(func.count(Alert.id)).filter(Alert.direction == "short").scalar() or 0
        
        return {
            **metrics,
            "open_alerts": open_alerts,
            "long_count": long_count,
            "short_count": short_count,
        }


@router.get("/dashboard", response_class=HTMLResponse)
def alert_dashboard() -> HTMLResponse:
    """Render the alert history dashboard page"""
    html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GanttGold - Alert History</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            color: #fff;
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            text-align: center;
            margin-bottom: 30px;
        }
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            background: linear-gradient(135deg, #d4af37 0%, #ffd700 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 20px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        .stat-card h3 {
            font-size: 0.9em;
            color: #aaa;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        .stat-card .value {
            font-size: 2em;
            font-weight: bold;
            color: #d4af37;
        }
        .filters {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 30px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        .filters h3 {
            margin-bottom: 15px;
        }
        .filter-row {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
        }
        .filter-group {
            display: flex;
            flex-direction: column;
        }
        .filter-group label {
            margin-bottom: 5px;
            font-size: 0.9em;
            color: #aaa;
        }
        .filter-group select,
        .filter-group input {
            padding: 10px;
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.3);
            background: rgba(0, 0, 0, 0.3);
            color: #fff;
            font-size: 1em;
        }
        .filter-group select:focus,
        .filter-group input:focus {
            outline: none;
            border-color: #d4af37;
        }
        .alerts-table {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            overflow: hidden;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        thead {
            background: rgba(0, 0, 0, 0.3);
        }
        th {
            padding: 15px;
            text-align: left;
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.85em;
            letter-spacing: 1px;
            color: #d4af37;
        }
        td {
            padding: 15px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
        }
        tr:hover {
            background: rgba(255, 255, 255, 0.05);
        }
        .badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
            text-transform: uppercase;
        }
        .badge.long {
            background: #51cf66;
            color: #000;
        }
        .badge.short {
            background: #ff6b6b;
            color: #fff;
        }
        .badge.tp_hit {
            background: #51cf66;
            color: #000;
        }
        .badge.sl_hit {
            background: #ff6b6b;
            color: #fff;
        }
        .badge.open {
            background: #888;
            color: #fff;
        }
        .loading {
            text-align: center;
            padding: 40px;
            color: #aaa;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 Alert History Dashboard</h1>
            <p>Track your trading signals and performance</p>
        </div>
        
        <div class="stats-grid" id="stats-grid">
            <div class="stat-card">
                <h3>Total Alerts</h3>
                <div class="value" id="total-alerts">-</div>
            </div>
            <div class="stat-card">
                <h3>Win Rate</h3>
                <div class="value" id="win-rate">-</div>
            </div>
            <div class="stat-card">
                <h3>TP Hit</h3>
                <div class="value" id="tp-hit">-</div>
            </div>
            <div class="stat-card">
                <h3>SL Hit</h3>
                <div class="value" id="sl-hit">-</div>
            </div>
            <div class="stat-card">
                <h3>Avg R:R</h3>
                <div class="value" id="avg-rr">-</div>
            </div>
            <div class="stat-card">
                <h3>Open Alerts</h3>
                <div class="value" id="open-alerts">-</div>
            </div>
        </div>
        
        <div class="filters">
            <h3>Filters</h3>
            <div class="filter-row">
                <div class="filter-group">
                    <label>Direction</label>
                    <select id="filter-direction">
                        <option value="">All</option>
                        <option value="long">Long</option>
                        <option value="short">Short</option>
                    </select>
                </div>
                <div class="filter-group">
                    <label>Outcome</label>
                    <select id="filter-outcome">
                        <option value="">All</option>
                        <option value="tp_hit">TP Hit</option>
                        <option value="sl_hit">SL Hit</option>
                        <option value="open">Open</option>
                    </select>
                </div>
                <div class="filter-group">
                    <label>Start Date</label>
                    <input type="date" id="filter-start-date">
                </div>
                <div class="filter-group">
                    <label>End Date</label>
                    <input type="date" id="filter-end-date">
                </div>
            </div>
        </div>
        
        <div class="alerts-table">
            <div class="loading" id="loading">Loading alerts...</div>
            <table id="alerts-table" style="display: none;">
                <thead>
                    <tr>
                        <th>Time</th>
                        <th>Direction</th>
                        <th>Price</th>
                        <th>Zone</th>
                        <th>TP</th>
                        <th>SL</th>
                        <th>Outcome</th>
                        <th>R:R</th>
                    </tr>
                </thead>
                <tbody id="alerts-tbody">
                </tbody>
            </table>
        </div>
    </div>
    
    <script>
        async function loadStats() {
            try {
                const response = await fetch('/alerts/stats');
                const stats = await response.json();
                
                document.getElementById('total-alerts').textContent = stats.total_alerts;
                document.getElementById('win-rate').textContent = stats.win_rate + '%';
                document.getElementById('tp-hit').textContent = stats.tp_hit;
                document.getElementById('sl-hit').textContent = stats.sl_hit;
                document.getElementById('avg-rr').textContent = stats.avg_risk_reward.toFixed(2);
                document.getElementById('open-alerts').textContent = stats.open_alerts;
            } catch (error) {
                console.error('Error loading stats:', error);
            }
        }
        
        async function loadAlerts() {
            const direction = document.getElementById('filter-direction').value;
            const outcome = document.getElementById('filter-outcome').value;
            const startDate = document.getElementById('filter-start-date').value;
            const endDate = document.getElementById('filter-end-date').value;
            
            const params = new URLSearchParams();
            if (direction) params.append('direction', direction);
            if (outcome) params.append('outcome', outcome);
            if (startDate) params.append('start_date', startDate + 'T00:00:00');
            if (endDate) params.append('end_date', endDate + 'T23:59:59');
            params.append('limit', '100');
            
            try {
                document.getElementById('loading').style.display = 'block';
                document.getElementById('alerts-table').style.display = 'none';
                
                const response = await fetch('/alerts/?' + params.toString());
                const alerts = await response.json();
                
                const tbody = document.getElementById('alerts-tbody');
                tbody.innerHTML = '';
                
                if (alerts.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; padding: 40px; color: #aaa;">No alerts found</td></tr>';
                } else {
                    alerts.forEach(alert => {
                        const row = document.createElement('tr');
                        const date = new Date(alert.created_at);
                        const risk = Math.abs(alert.price - alert.sl);
                        const reward = Math.abs(alert.tp - alert.price);
                        const rr = risk > 0 ? (reward / risk).toFixed(2) : '-';
                        
                        const outcomeBadge = alert.outcome 
                            ? `<span class="badge ${alert.outcome}">${alert.outcome.replace('_', ' ')}</span>`
                            : '<span class="badge open">Open</span>';
                        
                        row.innerHTML = `
                            <td>${date.toLocaleString()}</td>
                            <td><span class="badge ${alert.direction}">${alert.direction.toUpperCase()}</span></td>
                            <td>${alert.price.toFixed(2)}</td>
                            <td>${alert.zone_type} (${alert.zone_low.toFixed(2)}-${alert.zone_high.toFixed(2)})</td>
                            <td>${alert.tp.toFixed(2)}</td>
                            <td>${alert.sl.toFixed(2)}</td>
                            <td>${outcomeBadge}</td>
                            <td>${rr}</td>
                        `;
                        tbody.appendChild(row);
                    });
                }
                
                document.getElementById('loading').style.display = 'none';
                document.getElementById('alerts-table').style.display = 'table';
                
                // Reload stats after filtering
                loadStats();
            } catch (error) {
                console.error('Error loading alerts:', error);
                document.getElementById('loading').textContent = 'Error loading alerts';
            }
        }
        
        // Add event listeners to filters
        document.getElementById('filter-direction').addEventListener('change', loadAlerts);
        document.getElementById('filter-outcome').addEventListener('change', loadAlerts);
        document.getElementById('filter-start-date').addEventListener('change', loadAlerts);
        document.getElementById('filter-end-date').addEventListener('change', loadAlerts);
        
        // Initial load
        loadStats();
        loadAlerts();
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html)


@router.post("/{alert_id}/snooze")
def snooze_alert(alert_id: int, hours: int = Query(24, ge=1, le=168)) -> dict:
    """Snooze an alert for a specified number of hours"""
    with get_session() as session:
        alert = session.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        snooze_until = datetime.utcnow() + timedelta(hours=hours)
        alert.snoozed_until = snooze_until
        session.commit()
        
        return {
            "success": True,
            "alert_id": alert_id,
            "snoozed_until": snooze_until.isoformat(),
            "hours": hours
        }


@router.post("/{alert_id}/unsnooze")
def unsnooze_alert(alert_id: int) -> dict:
    """Remove snooze from an alert"""
    with get_session() as session:
        alert = session.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        alert.snoozed_until = None
        session.commit()
        
        return {
            "success": True,
            "alert_id": alert_id,
            "message": "Alert unsnoozed"
        }


