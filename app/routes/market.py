import json
from datetime import datetime
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, JSONResponse
from ..services.market_state import get_current_equilibrium
from ..services.market_hours import get_market_status

router = APIRouter()


@router.get("/equilibrium")
async def equilibrium() -> dict:
    return await get_current_equilibrium()


@router.get("/equilibrium/preview", response_class=HTMLResponse)
async def equilibrium_preview() -> HTMLResponse:
    data = await get_current_equilibrium()
    if "error" in data:
        msg = data["error"]
        html = f"""
        <html><head><meta charset="utf-8"/><title>GanttGold Error</title></head>
        <body style="background:#111;color:#f2f2f2;font-family:Arial;padding:24px">
        <h2>Unable to render equilibrium</h2>
        <p>{msg}</p>
        <p>Hint: AlphaVantage free tier can rate-limit. Try again in ~60s.</p>
        </body></html>
        """.strip()
        return HTMLResponse(content=html, status_code=200)
    box = data["equilibrium_box"]
    price = float(data["price"])  # Ensure it's a float
    high = float(box["high"])
    low = float(box["low"])
    mid = float(box["mid"])
    direction = box.get("direction", "SHORT")  # Default to SHORT if not present
    range_span = max(high - low, 1e-6)
    
    # Determine box color based on direction
    if direction == "SHORT":
        box_color = "#ff6b6b"  # Red for bearish/shorts
        direction_label = "SHORT"
    else:
        box_color = "#51cf66"  # Green for bullish/longs
        direction_label = "LONG"

    def pct(value: float) -> float:
        return (high - value) / range_span * 100

    price_pct = pct(price)
    # Ensure price is formatted consistently
    price_formatted = f"{price:.2f}"
    # Determine if price is in a tradeable zone
    # Only show "Discount" when price < 40% (for long trades)
    # Show "not in range" for everything else (premium zone, neutral zone)
    mid_pct = pct(mid)
    if price_pct < 40:  # Price is in discount zone (below 40%) - looking for longs
        bias = "Discount"
        bias_color = "#51cf66"
    else:  # Price is in premium zone or neutral - not in trade range
        bias = "Price isn't where you want to be right now"
        bias_color = "#888"
    
    # Extract and serialize chart data for JavaScript
    try:
        chart_data = data.get("chart_data", [])
        if not chart_data:
            chart_data = []
        chart_data_json = json.dumps(chart_data)
    except Exception as e:
        # Fallback to empty array if serialization fails
        chart_data_json = "[]"
    
    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>GanttGold Equilibrium</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            :root {{
                --box-color: {box_color};
                --box-glow: {box_color}40;
            }}
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                background: linear-gradient(135deg, #0a0a0a 0%, #1a1a2e 50%, #16213e 100%);
                color: #f2f2f2;
                height: 100vh;
                overflow: hidden;
                display: flex;
                flex-direction: column;
            }}
            .header {{
                padding: 24px 32px;
                background: rgba(0, 0, 0, 0.4);
                backdrop-filter: blur(10px);
                border-bottom: 1px solid rgba(212, 175, 55, 0.2);
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-shrink: 0;
            }}
            .header h1 {{
                font-size: 28px;
                font-weight: 700;
                background: linear-gradient(135deg, #d4af37 0%, #ffd700 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }}
            .header-info {{
                display: flex;
                gap: 32px;
                align-items: center;
            }}
            .price-display {{
                text-align: right;
            }}
            .price-value {{
                font-size: 36px;
                font-weight: 700;
                color: #ffd700;
                line-height: 1;
                margin-bottom: 4px;
            }}
            .price-label {{
                font-size: 12px;
                color: #888;
                text-transform: uppercase;
                letter-spacing: 1px;
            }}
            .bias-badge {{
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
                font-weight: 600;
                background: {bias_color}20;
                border: 1px solid {bias_color};
                color: {bias_color};
            }}
            .container {{
                flex: 1;
                display: flex;
                padding: 32px;
                gap: 32px;
                overflow: hidden;
            }}
            .box-container {{
                flex: 1;
                display: flex;
                flex-direction: column;
                min-width: 0;
                padding: 0 160px;
            }}
            .box {{
                position: relative;
                flex: 1;
                min-height: 500px;
                border: 3px solid var(--box-color, #d4af37);
                border-radius: 12px;
                margin: 0 auto;
                width: 100%;
                max-width: 800px;
                background: linear-gradient(180deg, 
                    rgba(17, 17, 17, 0.6) 0%, 
                    rgba(17, 17, 17, 0.8) 100%);
                box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5),
                    inset 0 0 60px var(--box-glow, rgba(212, 175, 55, 0.1)),
                    0 0 20px var(--box-glow, rgba(212, 175, 55, 0.2));
                overflow: visible;  /* Allow markers to extend outside */
            }}
            .direction-label {{
                position: absolute;
                top: 16px;
                left: 16px;
                background: var(--box-color, #d4af37);
                color: #fff;
                padding: 8px 16px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 1px;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3),
                    0 0 15px var(--box-glow, rgba(212, 175, 55, 0.4));
                z-index: 10;
            }}
            .chart-canvas {{
                position: absolute;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                z-index: 1;
                pointer-events: none;
                border-radius: 9px;  /* Match box border-radius minus border (12px - 3px) */
            }}
            .marker {{
                position: absolute;
                left: 0;
                right: 0;
                width: 100%;
                border-top: 2px dashed rgba(255, 255, 255, 0.25);
                transition: all 0.3s ease;
                z-index: 5;
            }}
            .marker-label {{
                position: absolute;
                left: -140px;
                top: -20px;
                background: rgba(0, 0, 0, 0.95);
                padding: 8px 14px;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 700;
                color: #fff;
                border: 2px solid rgba(212, 175, 55, 0.5);
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), 0 0 20px rgba(212, 175, 55, 0.3);
                white-space: nowrap;
                min-width: 120px;
                text-align: center;
                z-index: 20;
            }}
            .marker-label::after {{
                content: '';
                position: absolute;
                right: -8px;
                top: 50%;
                transform: translateY(-50%);
                width: 0;
                height: 0;
                border-top: 6px solid transparent;
                border-bottom: 6px solid transparent;
                border-left: 8px solid currentColor;
            }}
            .marker.high .marker-label::after {{
                border-left-color: #ff6b6b;
            }}
            .marker.low .marker-label::after {{
                border-left-color: #51cf66;
            }}
            .marker.mid .marker-label::after {{
                border-left-color: #d4af37;
            }}
            .marker.high .marker-label {{
                background: rgba(255, 107, 107, 0.95);
                border-color: #ff6b6b;
                color: #fff;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), 0 0 20px rgba(255, 107, 107, 0.5);
            }}
            .marker.low .marker-label {{
                background: rgba(81, 207, 102, 0.95);
                border-color: #51cf66;
                color: #fff;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), 0 0 20px rgba(81, 207, 102, 0.5);
            }}
            .marker.mid .marker-label {{
                background: rgba(212, 175, 55, 0.95);
                border-color: #d4af37;
                color: #000;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), 0 0 20px rgba(212, 175, 55, 0.5);
            }}
            .price-line {{
                border-top: 3px solid #ff7f50 !important;
                box-shadow: 0 0 12px rgba(255, 127, 80, 0.6);
                z-index: 10;
            }}
            .price-line::before {{
                content: '';
                position: absolute;
                left: 0;
                top: -2px;
                width: 8px;
                height: 8px;
                background: #ff7f50;
                border-radius: 50%;
                box-shadow: 0 0 8px rgba(255, 127, 80, 0.8);
            }}
            .price-line .marker-label {{
                background: rgba(255, 127, 80, 0.95);
                border-color: #ff7f50;
                color: #fff;
                font-weight: 700;
                font-size: 16px;
                left: auto;
                right: -140px;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), 0 0 20px rgba(255, 127, 80, 0.5);
            }}
            .price-line .marker-label::after {{
                left: -8px;
                right: auto;
                border-left: none;
                border-right: 8px solid #ff7f50;
            }}
            .info-panel {{
                width: 320px;
                background: rgba(0, 0, 0, 0.4);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(212, 175, 55, 0.2);
                border-radius: 12px;
                padding: 24px;
                display: flex;
                flex-direction: column;
                gap: 20px;
                flex-shrink: 0;
            }}
            .info-section {{
                padding-bottom: 20px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            }}
            .info-section:last-child {{
                border-bottom: none;
            }}
            .info-section h3 {{
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 1px;
                color: #888;
                margin-bottom: 12px;
            }}
            .info-row {{
                display: flex;
                justify-content: space-between;
                margin-bottom: 8px;
                font-size: 14px;
            }}
            .info-row .label {{
                color: #aaa;
            }}
            .info-row .value {{
                color: #fff;
                font-weight: 600;
            }}
            .status {{
                position: absolute;
                bottom: 16px;
                left: 50%;
                transform: translateX(-50%);
                font-size: 12px;
                color: #666;
                text-align: center;
            }}
            @keyframes pulse {{
                0%, 100% {{ opacity: 1; }}
                50% {{ opacity: 0.6; }}
            }}
            .price-value {{
                animation: pulse 2s ease-in-out infinite;
            }}
        </style>
        <script>
            let refreshInterval;
            let chartCtx = null;
            
            function drawCandlesticks(boxHigh, boxLow, boxWidth, boxHeight, zones = []) {{
                
                const canvas = document.getElementById('chart-canvas');
                if (!canvas) return;
                
                // Get the actual rendered size of the canvas element
                const rect = canvas.getBoundingClientRect();
                const actualWidth = rect.width;
                const actualHeight = rect.height;
                
                // Set canvas internal resolution to match rendered size
                // This ensures crisp rendering and proper fit
                canvas.width = actualWidth;
                canvas.height = actualHeight;
                
                // Use actual dimensions for drawing
                const drawWidth = actualWidth;
                const drawHeight = actualHeight;
                
                if (!chartCtx) {{
                    chartCtx = canvas.getContext('2d');
                }}
                
                // Clear canvas
                chartCtx.clearRect(0, 0, canvas.width, canvas.height);
                
                // Set up clipping path to ensure all drawing stays within canvas bounds
                chartCtx.save();
                chartCtx.beginPath();
                chartCtx.rect(0, 0, drawWidth, drawHeight);
                chartCtx.clip();
                
                // Scale chart to exactly match box boundaries (swing high to swing low)
                // Use actual canvas dimensions for drawing
                const rangeSpan = Math.max(boxHigh - boxLow, 1e-6);
                const boxMid = (boxHigh + boxLow) / 2;
                const priceToY = (price) => {{
                    // Map price to Y coordinate: boxHigh maps to 0 (top), boxLow maps to drawHeight (bottom)
                    const normalizedPrice = (boxHigh - price) / rangeSpan;
                    return normalizedPrice * drawHeight;
                }};
                
                // Calculate positions for reference lines
                const swingHighY = priceToY(boxHigh);  // Should be 0 (top)
                const swingLowY = priceToY(boxLow);    // Should be drawHeight (bottom)
                const midY = priceToY(boxMid);         // 50% line
                
                // Draw shaded gantt box background (semi-transparent green)
                // This represents the equilibrium box area
                chartCtx.fillStyle = 'rgba(34, 139, 34, 0.15)';  // Dark green with transparency
                chartCtx.fillRect(0, swingHighY, drawWidth, swingLowY - swingHighY);
                
                // Draw diagonal line from top-left to bottom-right of the box
                chartCtx.strokeStyle = 'rgba(128, 128, 128, 0.5)';  // Gray dashed line
                chartCtx.lineWidth = 2;
                chartCtx.setLineDash([8, 4]);
                chartCtx.beginPath();
                chartCtx.moveTo(0, swingHighY);
                chartCtx.lineTo(drawWidth, swingLowY);
                chartCtx.stroke();
                
                // Draw swing high and low reference lines (dashed white)
                chartCtx.strokeStyle = 'rgba(255, 255, 255, 0.8)';
                chartCtx.lineWidth = 2;
                chartCtx.setLineDash([6, 4]);
                
                // Swing high line (top boundary)
                chartCtx.beginPath();
                chartCtx.moveTo(0, swingHighY);
                chartCtx.lineTo(drawWidth, swingHighY);
                chartCtx.stroke();
                
                // Swing low line (bottom boundary)
                chartCtx.beginPath();
                chartCtx.moveTo(0, swingLowY);
                chartCtx.lineTo(drawWidth, swingLowY);
                chartCtx.stroke();
                
                // Draw 50% midline (solid line)
                chartCtx.strokeStyle = 'rgba(81, 207, 102, 0.8)';  // Green for 50% line
                chartCtx.lineWidth = 2;
                chartCtx.setLineDash([]);  // Solid line
                chartCtx.beginPath();
                chartCtx.moveTo(0, midY);
                chartCtx.lineTo(drawWidth, midY);
                chartCtx.stroke();
                
                // Restore context (remove clipping)
                chartCtx.restore();
            }}
            
            function updatePrice() {{
                fetch('/market/equilibrium')
                    .then(r => r.json())
                    .then(data => {{
                        if (data.error) {{
                            document.getElementById('status').textContent = 'Error: ' + data.error;
                            return;
                        }}
                        const box = data.equilibrium_box;
                        // Ensure price is a number and use exact same value everywhere
                        const price = parseFloat(data.price);
                        const high = parseFloat(box.high);
                        const low = parseFloat(box.low);
                        const mid = parseFloat(box.mid);
                        const rangeSpan = Math.max(high - low, 1e-6);
                        const pct = (val) => (high - val) / rangeSpan * 100;
                        const pricePct = pct(price);
                        // Format price once and reuse
                        const priceFormatted = price.toFixed(2);
                        
                        // Determine if price is in a tradeable zone (same logic as server)
                        // Only show "Discount" when price < 40% (for longs)
                        // Show "not in range" for everything else
                        let bias, biasColor;
                        if (pricePct < 40) {{
                            bias = 'Discount';
                            biasColor = '#51cf66';
                        }} else {{
                            bias = 'Price isn\\'t where you want to be right now';
                            biasColor = '#888';
                        }}
                        
                        // Update all price displays with the exact same formatted value
                        document.getElementById('price').textContent = priceFormatted;
                        document.getElementById('price-info').textContent = priceFormatted;
                        document.getElementById('price-label').textContent = priceFormatted;
                        document.getElementById('price-line').style.top = pricePct + '%';
                        document.getElementById('bias').textContent = bias;
                        document.getElementById('bias').style.background = biasColor + '20';
                        document.getElementById('bias').style.borderColor = biasColor;
                        document.getElementById('bias').style.color = biasColor;
                        document.getElementById('status').textContent = 'Last updated: ' + new Date().toLocaleTimeString();
                        
                        // Update direction label and box color
                        const direction = box.direction || 'SHORT';
                        const directionLabel = direction === 'SHORT' ? 'SHORT' : 'LONG';
                        const boxColor = direction === 'SHORT' ? '#ff6b6b' : '#51cf66';
                        const boxGlow = boxColor + '40';
                        
                        document.getElementById('direction-label').textContent = directionLabel;
                        const boxElement = document.querySelector('.box');
                        if (boxElement) {{
                            boxElement.style.borderColor = boxColor;
                            boxElement.style.boxShadow = `0 8px 32px rgba(0, 0, 0, 0.5), inset 0 0 60px ${{boxGlow}}, 0 0 20px ${{boxGlow}}`;
                        }}
                        const directionLabelEl = document.getElementById('direction-label');
                        if (directionLabelEl) {{
                            directionLabelEl.style.background = boxColor;
                            directionLabelEl.style.boxShadow = `0 4px 12px rgba(0, 0, 0, 0.3), 0 0 15px ${{boxGlow}}`;
                        }}
                        
                        // Draw box with zones
                        lastBoxHigh = high;
                        lastBoxLow = low;
                        const zones = data.zones || [];
                        lastZones = zones;
                        if (boxElement) {{
                            // Use the box's client dimensions (content area, excluding border)
                            const chartWidth = boxElement.clientWidth;
                            const chartHeight = boxElement.clientHeight;
                            drawCandlesticks(high, low, chartWidth, chartHeight, zones);
                        }}
                    }})
                    .catch(err => {{
                        document.getElementById('status').textContent = 'Error: ' + err.message;
                    }});
            }}
            let lastBoxHigh = null;
            let lastBoxLow = null;
            let lastZones = null;
            
            function redrawChart() {{
                if (lastBoxHigh !== null && lastBoxLow !== null) {{
                    const boxElement = document.querySelector('.box');
                    if (boxElement) {{
                        // Use the box's client dimensions (content area, excluding border)
                        const chartWidth = boxElement.clientWidth;
                        const chartHeight = boxElement.clientHeight;
                        drawCandlesticks(lastBoxHigh, lastBoxLow, chartWidth, chartHeight, lastZones || []);
                    }}
                }}
            }}
            
            // Initial data from server
            const initialHigh = {high};
            const initialLow = {low};
            const initialZones = {json.dumps(data.get("zones", []))};
            
            window.addEventListener('load', () => {{
                // Draw initial box with zones
                lastBoxHigh = initialHigh;
                lastBoxLow = initialLow;
                lastZones = initialZones;
                setTimeout(() => {{
                    const boxElement = document.querySelector('.box');
                    if (boxElement) {{
                        // Use the box's client dimensions (content area, excluding border)
                        const chartWidth = boxElement.clientWidth;
                        const chartHeight = boxElement.clientHeight;
                        drawCandlesticks(initialHigh, initialLow, chartWidth, chartHeight, initialZones);
                    }}
                }}, 100);
                updatePrice();
                refreshInterval = setInterval(updatePrice, 10000);
            }});
            window.addEventListener('resize', () => {{
                redrawChart();
            }});
            window.addEventListener('beforeunload', () => {{
                if (refreshInterval) clearInterval(refreshInterval);
            }});
            
            // Risk/Reward Calculator
            function calculateRR() {{
                const entry = parseFloat(document.getElementById('calc-entry').value) || 0;
                const tp = parseFloat(document.getElementById('calc-tp').value) || 0;
                const sl = parseFloat(document.getElementById('calc-sl').value) || 0;
                
                if (entry === 0 || tp === 0 || sl === 0) {{
                    document.getElementById('calc-risk').textContent = '-';
                    document.getElementById('calc-reward').textContent = '-';
                    document.getElementById('calc-rr').textContent = '-';
                    return;
                }}
                
                // Determine direction based on entry relative to TP/SL
                let risk, reward;
                if (tp > entry) {{
                    // Long position
                    risk = Math.abs(entry - sl);
                    reward = Math.abs(tp - entry);
                }} else {{
                    // Short position
                    risk = Math.abs(entry - sl);
                    reward = Math.abs(entry - tp);
                }}
                
                const rr = risk > 0 ? (reward / risk).toFixed(2) : '0.00';
                
                document.getElementById('calc-risk').textContent = risk.toFixed(2);
                document.getElementById('calc-reward').textContent = reward.toFixed(2);
                document.getElementById('calc-rr').textContent = rr + ':1';
            }}
            
            // Add event listeners to calculator inputs
            document.addEventListener('DOMContentLoaded', () => {{
                document.getElementById('calc-entry').addEventListener('input', calculateRR);
                document.getElementById('calc-tp').addEventListener('input', calculateRR);
                document.getElementById('calc-sl').addEventListener('input', calculateRR);
                calculateRR(); // Initial calculation
                
                // Export button
                document.getElementById('export-btn').addEventListener('click', async () => {{
                    try {{
                        const response = await fetch('/market/equilibrium');
                        const data = await response.json();
                        
                        const exportData = {{
                            symbol: data.symbol,
                            price: data.price,
                            equilibrium_box: data.equilibrium_box,
                            markers: data.markers,
                            exported_at: new Date().toISOString()
                        }};
                        
                        const blob = new Blob([JSON.stringify(exportData, null, 2)], {{ type: 'application/json' }});
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `ganttgold-export-${{data.symbol}}-${{new Date().toISOString().split('T')[0]}}.json`;
                        document.body.appendChild(a);
                        a.click();
                        document.body.removeChild(a);
                        URL.revokeObjectURL(url);
                    }} catch (error) {{
                        console.error('Export failed:', error);
                        alert('Failed to export data');
                    }}
                }});
            }});
        </script>
    </head>
    <body>
        <div class="header">
            <h1>GanttGold Equilibrium</h1>
            <div class="header-info">
                <div class="price-display">
                    <div class="price-label">Current Price</div>
                    <div class="price-value" id="price">{price_formatted}</div>
                </div>
                <div class="bias-badge" id="bias">{bias}</div>
            </div>
        </div>
        <div class="container">
            <div class="box-container">
                <div class="box">
                    <canvas id="chart-canvas" class="chart-canvas"></canvas>
                    <div class="direction-label" id="direction-label">{direction_label}</div>
                    <div class="marker high" style="top: {pct(high)}%;">
                        <span class="marker-label">100% — {high:.2f}</span>
                    </div>
                    <div class="marker mid" style="top: {pct(mid)}%;">
                        <span class="marker-label">50% — {mid:.2f}</span>
                    </div>
                    <div class="marker low" style="top: {pct(low)}%;">
                        <span class="marker-label">0% — {low:.2f}</span>
                    </div>
                    <div id="price-line" class="marker price-line" style="top: {price_pct}%;">
                        <span class="marker-label" id="price-label">{price_formatted}</span>
                    </div>
                    <div class="status" id="status">Loading...</div>
                </div>
            </div>
            <div class="info-panel">
                <div class="info-section">
                    <h3>Equilibrium Range</h3>
                    <div class="info-row">
                        <span class="label">High (100%)</span>
                        <span class="value">{high:.2f}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Mid (50%)</span>
                        <span class="value">{mid:.2f}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Low (0%)</span>
                        <span class="value">{low:.2f}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Range</span>
                        <span class="value">{range_span:.2f}</span>
                    </div>
                </div>
                <div class="info-section">
                    <h3>Price Position</h3>
                    <div class="info-row">
                        <span class="label">Current</span>
                        <span class="value" id="price-info">{price_formatted}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">From High</span>
                        <span class="value">{high - price:.2f}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">From Low</span>
                        <span class="value">{price - low:.2f}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Position</span>
                        <span class="value">{100 - price_pct:.1f}%</span>
                    </div>
                </div>
                <div class="info-section">
                    <h3>Timeframe</h3>
                    <div class="info-row">
                        <span class="label">Symbol</span>
                        <span class="value">{data["symbol"]}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">High Date</span>
                        <span class="value">{box["high_time"]}</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Low Date</span>
                        <span class="value">{box["low_time"]}</span>
                    </div>
                </div>
                <div class="info-section">
                    <h3>Risk/Reward Calculator</h3>
                    <div class="info-row">
                        <span class="label">Entry Price</span>
                        <input type="number" id="calc-entry" step="0.01" value="{price:.2f}" style="width: 100px; padding: 4px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.3); background: rgba(0,0,0,0.3); color: #fff;">
                    </div>
                    <div class="info-row">
                        <span class="label">Take Profit</span>
                        <input type="number" id="calc-tp" step="0.01" value="{high:.2f}" style="width: 100px; padding: 4px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.3); background: rgba(0,0,0,0.3); color: #fff;">
                    </div>
                    <div class="info-row">
                        <span class="label">Stop Loss</span>
                        <input type="number" id="calc-sl" step="0.01" value="{low:.2f}" style="width: 100px; padding: 4px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.3); background: rgba(0,0,0,0.3); color: #fff;">
                    </div>
                    <div class="info-row" style="margin-top: 12px; padding-top: 12px; border-top: 1px solid rgba(255,255,255,0.1);">
                        <span class="label">Risk</span>
                        <span class="value" id="calc-risk">-</span>
                    </div>
                    <div class="info-row">
                        <span class="label">Reward</span>
                        <span class="value" id="calc-reward">-</span>
                    </div>
                    <div class="info-row">
                        <span class="label">R:R Ratio</span>
                        <span class="value" id="calc-rr" style="font-weight: bold; color: #d4af37;">-</span>
                    </div>
                </div>
                <div class="info-section">
                    <h3>Export</h3>
                    <button id="export-btn" style="width: 100%; padding: 12px; border-radius: 8px; border: none; background: linear-gradient(135deg, #d4af37 0%, #ffd700 100%); color: #000; font-weight: bold; cursor: pointer; margin-top: 10px;">
                        📥 Export Box Data (JSON)
                    </button>
                </div>
            </div>
        </div>
    </body>
    </html>
    """.strip()
    return HTMLResponse(content=html)


@router.get("/status")
async def market_status() -> dict:
    """Get current market status (open/closed)"""
    return get_market_status()


@router.get("/equilibrium/export")
async def export_equilibrium(format: str = "json") -> JSONResponse:
    """Export equilibrium box data in JSON format"""
    data = await get_current_equilibrium()
    if "error" in data:
        return JSONResponse(content={"error": data["error"]}, status_code=500)
    
    export_data = {
        "symbol": data["symbol"],
        "price": data["price"],
        "equilibrium_box": data["equilibrium_box"],
        "markers": data.get("markers", []),
        "exported_at": datetime.utcnow().isoformat()
    }
    
    return JSONResponse(content=export_data)


