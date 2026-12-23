/* Canvas painters for the spread/overlay views. Kept dependency-free. */

const PAD = { left: 44, right: 14, top: 18, bottom: 26 };

function setup(canvas, height) {
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(1, Math.floor(rect.width));
  const px = Math.max(1, Math.floor(height));
  canvas.width = Math.floor(width * dpr);
  canvas.height = Math.floor(px * dpr);
  const context = canvas.getContext("2d");
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, px);
  return { context, width, height: px };
}

function line(context, x1, y1, x2, y2, color, width = 1, dash = []) {
  context.save();
  context.strokeStyle = color;
  context.lineWidth = width;
  context.setLineDash(dash);
  context.beginPath();
  context.moveTo(x1, y1);
  context.lineTo(x2, y2);
  context.stroke();
  context.restore();
}

function grid(context, width, height, min, max, format) {
  const left = PAD.left;
  const right = width - PAD.right;
  const top = PAD.top;
  const bottom = height - PAD.bottom;
  context.save();
  context.fillStyle = "#636b78";
  context.font = '9px "JetBrains Mono", monospace';
  context.textAlign = "right";
  context.textBaseline = "middle";
  for (let index = 0; index <= 4; index += 1) {
    const value = min + ((max - min) * index) / 4;
    const y = bottom - ((value - min) / (max - min)) * (bottom - top);
    context.strokeStyle = "rgba(35,38,45,0.85)";
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(right, y);
    context.stroke();
    context.fillText(format(value), left - 7, y);
  }
  context.textAlign = "center";
  context.textBaseline = "top";
  context.fillStyle = "#4b525d";
  for (let index = 0; index <= 4; index += 1) {
    const x = left + ((right - left) * index) / 4;
    context.fillText(String(index * 25), x, height - PAD.bottom + 7);
  }
  context.restore();
  return { left, right, top, bottom };
}

function area(context, points, colorTop, colorBottom) {
  if (points.length < 2) return;
  const { left, right, top, bottom } = points.bounds;
  const min = points.min;
  const max = points.max;
  const span = max - min || 1;
  const mapX = (index) => left + ((right - left) * index) / (points.values.length - 1);
  const mapY = (value) => bottom - ((value - min) / span) * (bottom - top);
  const gradient = context.createLinearGradient(0, top, 0, bottom);
  gradient.addColorStop(0, colorTop);
  gradient.addColorStop(1, colorBottom);
  context.save();
  context.fillStyle = gradient;
  context.beginPath();
  context.moveTo(mapX(0), bottom);
  points.values.forEach((value, index) => context.lineTo(mapX(index), mapY(value)));
  context.lineTo(mapX(points.values.length - 1), bottom);
  context.closePath();
  context.fill();
  context.restore();
  return { mapX, mapY, min, max };
}

export function drawSpread(canvas, result) {
  if (!canvas || !Array.isArray(result?.spread) || result.spread.length < 2) return false;
  const { context, width, height } = setup(canvas, 300);
  const values = result.spread;
  const min = Math.min(-3.5, ...values);
  const max = Math.max(3.5, ...values);
  const bounds = grid(context, width, height, min, max, (value) => value.toFixed(1));
  const mapped = area(context, { values, bounds, min, max }, "rgba(0,230,118,0.30)", "rgba(0,230,118,0.015)");
  const span = mapped.max - mapped.min || 1;
  const mapX = (index) => bounds.left + ((bounds.right - bounds.left) * index) / (values.length - 1);
  const mapY = (value) => bounds.bottom - ((value - mapped.min) / span) * (bounds.bottom - bounds.top);

  line(context, bounds.left, mapY(0), bounds.right, mapY(0), "rgba(232,234,238,0.35)", 1);
  line(context, bounds.left, mapY(-2), bounds.right, mapY(-2), "rgba(138,148,166,0.55)", 1, [5, 5]);
  line(context, bounds.left, mapY(2), bounds.right, mapY(2), "rgba(138,148,166,0.55)", 1, [5, 5]);
  line(context, bounds.left, mapY(-3.5), bounds.right, mapY(-3.5), "rgba(255,82,82,0.75)", 1, [2, 4]);
  line(context, bounds.left, mapY(3.5), bounds.right, mapY(3.5), "rgba(255,82,82,0.75)", 1, [2, 4]);

  context.save();
  context.strokeStyle = "#00e676";
  context.lineWidth = 1.8;
  context.beginPath();
  values.forEach((value, index) => {
    const x = mapX(index);
    const y = mapY(value);
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  });
  context.stroke();
  context.restore();

  const lastX = mapX(values.length - 1);
  const lastY = mapY(values[values.length - 1]);
  context.save();
  context.fillStyle = "#00e676";
  context.beginPath();
  context.arc(lastX, lastY, 3.5, 0, Math.PI * 2);
  context.fill();
  context.restore();

  context.save();
  context.fillStyle = "#8a94a6";
  context.font = '9px "JetBrains Mono", monospace';
  context.textAlign = "left";
  context.textBaseline = "bottom";
  context.fillText(`last z ${result.z_score?.toFixed(2) ?? "—"}`, bounds.left, bounds.top - 5);
  context.restore();
  return true;
}

export function drawOverlay(canvas, y, x) {
  if (!canvas || !Array.isArray(y) || !Array.isArray(x)) return false;
  const length = Math.min(y.length, x.length);
  if (length < 2) return false;
  const { context, width, height } = setup(canvas, 260);
  const split = Math.floor(height * 0.62);
  const topBottom = split - 8;
  const bottomTop = split + 14;
  const bottomBottom = height - PAD.bottom;

  context.save();
  context.strokeStyle = "rgba(35,38,45,0.9)";
  context.lineWidth = 1;
  context.beginPath();
  context.moveTo(PAD.left, split);
  context.lineTo(width - PAD.right, split);
  context.stroke();
  context.restore();

  const normalize = (values) => {
    const base = values[0] || 1;
    return values.slice(0, length).map((value) => ((value / base) - 1) * 100);
  };
  const yPct = normalize(y);
  const xPct = normalize(x);
  const all = [...yPct, ...xPct];
  const min = Math.min(-8, ...all);
  const max = Math.max(8, ...all);
  const span = max - min || 1;
  const mapY = (value) => topBottom - ((value - min) / span) * (topBottom - PAD.top);
  const mapX = (index) => PAD.left + ((width - PAD.left - PAD.right) * index) / (length - 1);

  context.save();
  context.strokeStyle = "#10b981";
  context.lineWidth = 1.8;
  context.beginPath();
  yPct.forEach((value, index) => {
    const px = mapX(index);
    const py = mapY(value);
    if (index === 0) context.moveTo(px, py);
    else context.lineTo(px, py);
  });
  context.stroke();
  context.strokeStyle = "#6366f1";
  context.beginPath();
  xPct.forEach((value, index) => {
    const px = mapX(index);
    const py = mapY(value);
    if (index === 0) context.moveTo(px, py);
    else context.lineTo(px, py);
  });
  context.stroke();
  context.restore();

  context.save();
  context.fillStyle = "#8a94a6";
  context.font = '9px "JetBrains Mono", monospace';
  context.textAlign = "left";
  context.textBaseline = "bottom";
  context.fillText("Y (emerald) / X (violet), normalized to 100", PAD.left, PAD.top - 5);
  context.restore();

  const candleWidth = Math.max(2, Math.min(8, (width - PAD.left - PAD.right) / length * 0.62));
  const yMin = Math.min(...y.slice(0, length));
  const yMax = Math.max(...y.slice(0, length));
  const ySpan = yMax - yMin || 1;
  const mapBottom = (value) => bottomBottom - ((value - yMin) / ySpan) * (bottomBottom - bottomTop);
  y.slice(0, length).forEach((value, index) => {
    const previous = index === 0 ? value : y[index - 1];
    const x = mapX(index);
    const up = value >= previous;
    const y0 = mapBottom(previous);
    const y1 = mapBottom(value);
    context.save();
    context.strokeStyle = up ? "rgba(16,185,129,0.8)" : "rgba(99,102,241,0.85)";
    context.fillStyle = up ? "rgba(16,185,129,0.75)" : "rgba(99,102,241,0.72)";
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(x, y0);
    context.lineTo(x, y1);
    context.stroke();
    const top = Math.min(y0, y1);
    context.fillRect(x - candleWidth / 2, top, candleWidth, Math.max(2, Math.abs(y1 - y0)));
    context.restore();
  });

  context.save();
  context.fillStyle = "#636b78";
  context.font = '8px "JetBrains Mono", monospace';
  context.textAlign = "left";
  context.textBaseline = "top";
  context.fillText("Y candle strip", PAD.left, bottomTop + 4);
  context.restore();
  return true;
}