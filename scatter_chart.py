"""Build the interactive scatter chart (hot_hand_scatter.html) from the per-order scatter data."""

import json
import math
import os

def generate_scatter_html(
    data_paths=None,
    output_path="hot_hand_scatter.html",
    title="Hot hand effect — all orders"
):
    """
    data_paths: dict mapping order to file path, e.g.
        {1: "data/scatter_data_order1.json", 2: "data/scatter_data_order2.json", 3: "data/scatter_data_order3.json"}
    """
    if data_paths is None:
        data_paths = {
            1: "data/scatter_data_order1.json",
            2: "data/scatter_data_order2.json",
            3: "data/scatter_data_order3.json"
        }

    all_data = {}
    for order, path in data_paths.items():
        with open(path, "r") as f:
            all_data[order] = json.load(f)

    js_data = json.dumps({str(k): v for k, v in all_data.items()})

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f8f8f6; color: #1a1a1a; padding: 2rem; }}
  h1 {{ font-size: 20px; font-weight: 500; margin-bottom: 6px; }}
  .subtitle {{ font-size: 13px; color: #666; margin-bottom: 1.5rem; }}
  .controls {{ display: flex; gap: 16px; align-items: center; margin-bottom: 1rem; flex-wrap: wrap; }}
  .controls label {{ font-size: 13px; color: #444; display: flex; align-items: center; gap: 6px; cursor: pointer; }}
  input[type=range] {{ font-size: 13px; padding: 4px 8px; border: 0.5px solid #ccc; border-radius: 6px; background: white; }}
  .stats {{ display: flex; gap: 12px; margin-bottom: 1.5rem; flex-wrap: wrap; }}
  .stat {{ background: white; border: 0.5px solid #e0e0e0; border-radius: 8px; padding: 10px 16px; text-align: center; min-width: 90px; }}
  .stat-val {{ font-size: 20px; font-weight: 500; }}
  .stat-label {{ font-size: 11px; color: #888; margin-top: 2px; }}
  .chart-wrap {{ background: white; border: 0.5px solid #e0e0e0; border-radius: 12px; padding: 1.5rem; position: relative; }}
  canvas {{ display: block; }}
  .tooltip {{ position: absolute; background: white; border: 0.5px solid #ccc; border-radius: 8px; padding: 10px 14px; font-size: 12px; pointer-events: none; display: none; box-shadow: 0 2px 8px rgba(0,0,0,0.08); max-width: 240px; z-index: 10; }}
  .tooltip strong {{ font-size: 13px; display: block; margin-bottom: 4px; }}
  .legend {{ display: flex; gap: 20px; margin-bottom: 1rem; flex-wrap: wrap; }}
  .legend-item {{ display: flex; align-items: center; gap: 6px; font-size: 13px; color: #444; }}
  .legend-dot {{ width: 12px; height: 12px; border-radius: 50%; }}
  .toggle-switch {{ position: relative; width: 36px; height: 20px; }}
  .toggle-switch input {{ opacity: 0; width: 0; height: 0; }}
  .slider-toggle {{ position: absolute; cursor: pointer; inset: 0; background: #ccc; border-radius: 20px; transition: 0.2s; }}
  .slider-toggle:before {{ content: ""; position: absolute; width: 14px; height: 14px; left: 3px; bottom: 3px; background: white; border-radius: 50%; transition: 0.2s; }}
  input:checked + .slider-toggle {{ background: #378ADD; }}
  input:checked + .slider-toggle:before {{ transform: translateX(16px); }}
  .order-toggle {{ display: flex; gap: 8px; }}
  .order-btn {{ padding: 4px 14px; border-radius: 20px; border: 1.5px solid; font-size: 12px; cursor: pointer; background: white; transition: 0.15s; font-weight: 500; }}
  .order-btn.active {{ color: white !important; }}
</style>
</head>
<body>

<h1>{title}</h1>
<p class="subtitle">Filled = significant (p &lt; 0.05). Hollow = not significant. Toggle orders on/off below.</p>

<div class="legend">
  <div class="legend-item"><div class="legend-dot" style="background:#378ADD;"></div>Order 1 (prev 1 shot)</div>
  <div class="legend-item"><div class="legend-dot" style="background:#1D9E75;"></div>Order 2 (prev 2 shots)</div>
  <div class="legend-item"><div class="legend-dot" style="background:#D85A30;"></div>Order 3 (prev 3 shots)</div>
  <div class="legend-item"><div class="legend-dot" style="border: 1.5px solid #888; background: white;"></div>Not significant</div>
  <div class="legend-item"><div class="legend-dot" style="background:#888;"></div>Significant</div>
</div>

<div class="controls">
  <label>Min attempts:
    <input type="range" id="min-attempts" min="10" max="500" step="10" value="50">
    <span id="min-attempts-out">50</span>
  </label>
  <label>Significant only:
    <input type="checkbox" id="sig-only">
  </label>
  <label>Show faces:
    <span class="toggle-switch">
      <input type="checkbox" id="face-toggle">
      <span class="slider-toggle"></span>
    </span>
  </label>
  <div class="order-toggle">
    <button class="order-btn active" id="btn-1" style="color:#378ADD; border-color:#378ADD;">Order 1</button>
    <button class="order-btn active" id="btn-2" style="color:#1D9E75; border-color:#1D9E75;">Order 2</button>
    <button class="order-btn active" id="btn-3" style="color:#D85A30; border-color:#D85A30;">Order 3</button>
  </div>
</div>

<div class="stats">
  <div class="stat"><div class="stat-val" id="total-count">—</div><div class="stat-label">total points</div></div>
  <div class="stat"><div class="stat-val" id="pos-count" style="color:#185FA5;">—</div><div class="stat-label">positive effect</div></div>
  <div class="stat"><div class="stat-val" id="neg-count" style="color:#A32D2D;">—</div><div class="stat-label">negative effect</div></div>
  <div class="stat"><div class="stat-val" id="sig-count" style="color:#0F6E56;">—</div><div class="stat-label">significant</div></div>
</div>

<div class="chart-wrap">
  <canvas id="chart" width="960" height="540"></canvas>
  <div class="tooltip" id="tooltip"></div>
</div>

<script>
const RAW_DATA = {js_data};

const COLORS = {{
  1: {{ fill: '#378ADD', stroke: '#185FA5' }},
  2: {{ fill: '#1D9E75', stroke: '#0F6E56' }},
  3: {{ fill: '#D85A30', stroke: '#993C1D' }}
}};

const canvas = document.getElementById('chart');
const ctx = canvas.getContext('2d');
const tooltip = document.getElementById('tooltip');
const PAD = {{ left: 65, right: 30, top: 30, bottom: 50 }};

let showFaces = false;
let sigOnly = false;
let minAttempts = 50;
let activeOrders = new Set([1, 2, 3]);
let imageCache = {{}};
let activePoints = [];

function getActivePoints() {{
  const pts = [];
  for (const order of activeOrders) {{
    const data = RAW_DATA[String(order)] || [];
    for (const p of data) {{
      if (p.total_attempts < minAttempts) continue;
      if (sigOnly && !p.significant) continue;
      pts.push({{ ...p, order }});
    }}
  }}
  return pts;
}}

function getScaleBounds(pts) {{
  const effects = pts.map(p => p.effect);
  const attempts = pts.map(p => p.total_attempts);
  return {{
    minE: Math.min(...effects) - 0.05,
    maxE: Math.max(...effects) + 0.05,
    minA: Math.min(...attempts),
    maxA: Math.max(...attempts)
  }};
}}

function toXY(p, bounds) {{
  const W = canvas.width - PAD.left - PAD.right;
  const H = canvas.height - PAD.top - PAD.bottom;
  const x = PAD.left + ((p.effect - bounds.minE) / (bounds.maxE - bounds.minE)) * W;
  const y = PAD.top + (1 - (p.total_attempts - bounds.minA) / (bounds.maxA - bounds.minA + 1)) * H;
  return {{ x, y }};
}}

function drawAxes(bounds) {{
  const W = canvas.width - PAD.left - PAD.right;
  const H = canvas.height - PAD.top - PAD.bottom;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Grid
  ctx.strokeStyle = '#e8e8e8';
  ctx.lineWidth = 0.5;
  for (let i = 0; i <= 5; i++) {{
    const y = PAD.top + (i / 5) * H;
    ctx.beginPath(); ctx.moveTo(PAD.left, y); ctx.lineTo(PAD.left + W, y); ctx.stroke();
    const x = PAD.left + (i / 5) * W;
    ctx.beginPath(); ctx.moveTo(x, PAD.top); ctx.lineTo(x, PAD.top + H); ctx.stroke();
  }}

  // Zero line
  const zeroX = PAD.left + ((0 - bounds.minE) / (bounds.maxE - bounds.minE)) * W;
  ctx.strokeStyle = '#bbb';
  ctx.lineWidth = 1;
  ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo(zeroX, PAD.top); ctx.lineTo(zeroX, PAD.top + H); ctx.stroke();
  ctx.setLineDash([]);

  // Axes
  ctx.strokeStyle = '#ccc';
  ctx.lineWidth = 0.5;
  ctx.beginPath(); ctx.moveTo(PAD.left, PAD.top); ctx.lineTo(PAD.left, PAD.top + H); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(PAD.left, PAD.top + H); ctx.lineTo(PAD.left + W, PAD.top + H); ctx.stroke();

  // X labels
  ctx.fillStyle = '#888';
  ctx.font = '11px -apple-system, sans-serif';
  ctx.textAlign = 'center';
  for (let i = 0; i <= 5; i++) {{
    const val = bounds.minE + (i / 5) * (bounds.maxE - bounds.minE);
    ctx.fillText(val.toFixed(2), PAD.left + (i / 5) * W, PAD.top + H + 18);
  }}

  // Y labels
  ctx.textAlign = 'right';
  for (let i = 0; i <= 5; i++) {{
    const val = Math.round(bounds.minA + (1 - i / 5) * (bounds.maxA - bounds.minA));
    ctx.fillText(val, PAD.left - 8, PAD.top + (i / 5) * H + 4);
  }}

  // Axis titles
  ctx.fillStyle = '#555';
  ctx.font = '12px -apple-system, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('Hot hand effect (\u0394)', PAD.left + W / 2, canvas.height - 8);
  ctx.save();
  ctx.translate(14, PAD.top + H / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText('Total 3PT attempts', 0, 0);
  ctx.restore();

  // Quadrant labels
  ctx.font = '11px -apple-system, sans-serif';
  ctx.fillStyle = '#185FA5';
  ctx.textAlign = 'left';
  ctx.fillText('hot hand \u2192', zeroX + 8, PAD.top + 16);
  ctx.fillStyle = '#A32D2D';
  ctx.textAlign = 'right';
  ctx.fillText('\u2190 cold hand', zeroX - 8, PAD.top + 16);
}}

function drawPoints(pts, bounds) {{
  // Draw order 3 first, then 2, then 1 so order 1 is on top
  const sorted = [...pts].sort((a, b) => b.order - a.order);

  for (const p of sorted) {{
    const {{ x, y }} = toXY(p, bounds);
    const c = COLORS[p.order];
    const r = 5;

    if (showFaces && imageCache[p.player]) {{
      ctx.save();
      ctx.beginPath();
      ctx.arc(x, y, r + 4, 0, Math.PI * 2);
      ctx.clip();
      ctx.drawImage(imageCache[p.player], x - r - 4, y - r - 4, (r + 4) * 2, (r + 4) * 2);
      ctx.restore();
      if (p.significant) {{
        ctx.strokeStyle = c.stroke;
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(x, y, r + 5, 0, Math.PI * 2); ctx.stroke();
      }}
    }} else if (p.significant) {{
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = c.fill;
      ctx.globalAlpha = 0.75;
      ctx.fill();
      ctx.globalAlpha = 1;
    }} else {{
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.strokeStyle = c.fill;
      ctx.lineWidth = 1.2;
      ctx.globalAlpha = 0.5;
      ctx.stroke();
      ctx.globalAlpha = 1;
    }}
  }}
}}

function preloadImages(pts, cb) {{
  let pending = 0;
  pts.forEach(p => {{
    if (p.headshot_url && !imageCache[p.player]) {{
      pending++;
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => {{ imageCache[p.player] = img; if (--pending === 0) cb(); }};
      img.onerror = () => {{ imageCache[p.player] = null; if (--pending === 0) cb(); }};
      img.src = p.headshot_url;
    }}
  }});
  if (pending === 0) cb();
}}

function updateStats(pts) {{
  document.getElementById('total-count').textContent = pts.length;
  document.getElementById('pos-count').textContent = pts.filter(p => p.effect > 0).length;
  document.getElementById('neg-count').textContent = pts.filter(p => p.effect <= 0).length;
  document.getElementById('sig-count').textContent = pts.filter(p => p.significant).length;
}}

function render() {{
  activePoints = getActivePoints();
  if (activePoints.length === 0) {{ ctx.clearRect(0, 0, canvas.width, canvas.height); return; }}
  const bounds = getScaleBounds(activePoints);
  drawAxes(bounds);
  if (showFaces) {{
    preloadImages(activePoints, () => drawPoints(activePoints, bounds));
  }} else {{
    drawPoints(activePoints, bounds);
  }}
  updateStats(activePoints);
}}

// Tooltip
canvas.addEventListener('mousemove', e => {{
  if (!activePoints.length) return;
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  const bounds = getScaleBounds(activePoints);

  let hit = null;
  for (const p of activePoints) {{
    const {{ x, y }} = toXY(p, bounds);
    if (Math.sqrt((x - mx) ** 2 + (y - my) ** 2) < 10) {{ hit = p; break; }}
  }}

  if (hit) {{
    const c = COLORS[hit.order];
    tooltip.style.display = 'block';
    tooltip.style.left = (mx + 16) + 'px';
    tooltip.style.top = (my - 10) + 'px';
    tooltip.innerHTML = `
      <strong style="color:${{c.fill}}">${{hit.player}}</strong>
      <span style="font-size:11px;color:#888;">Order ${{hit.order}}</span><br>
      Effect: ${{hit.effect > 0 ? '+' : ''}}${{hit.effect.toFixed(3)}}<br>
      p-value: ${{hit.p_value ?? 'n/a'}}<br>
      Attempts: ${{hit.total_attempts}}<br>
      ${{hit.significant ? '<span style="color:#0F6E56;font-weight:500;">Significant \u2713</span>' : '<span style="color:#888;">Not significant</span>'}}
    `;
    canvas.style.cursor = 'pointer';
  }} else {{
    tooltip.style.display = 'none';
    canvas.style.cursor = 'default';
  }}
}});

canvas.addEventListener('mouseleave', () => {{ tooltip.style.display = 'none'; }});

// Controls
document.getElementById('face-toggle').addEventListener('change', e => {{ showFaces = e.target.checked; render(); }});
document.getElementById('sig-only').addEventListener('change', e => {{ sigOnly = e.target.checked; render(); }});
document.getElementById('min-attempts').addEventListener('input', e => {{
  minAttempts = parseInt(e.target.value);
  document.getElementById('min-attempts-out').textContent = minAttempts;
  render();
}});

[1, 2, 3].forEach(order => {{
  const btn = document.getElementById(`btn-${{order}}`);
  btn.addEventListener('click', () => {{
    if (activeOrders.has(order)) {{
      activeOrders.delete(order);
      btn.classList.remove('active');
      btn.style.color = COLORS[order].fill;
      btn.style.background = 'white';
    }} else {{
      activeOrders.add(order);
      btn.classList.add('active');
      btn.style.background = COLORS[order].fill;
      btn.style.color = 'white';
      btn.style.borderColor = COLORS[order].fill;
    }}
    render();
  }});
  btn.style.background = COLORS[order].fill;
  btn.style.color = 'white';
  btn.style.borderColor = COLORS[order].fill;
}});

render();
</script>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Saved to {output_path}")
    return output_path


if __name__ == "__main__":
    generate_scatter_html(
        data_paths={
            1: "data/scatter_data_order1.json",
            2: "data/scatter_data_order2.json",
            3: "data/scatter_data_order3.json"
        },
        output_path="hot_hand_scatter.html"
    )