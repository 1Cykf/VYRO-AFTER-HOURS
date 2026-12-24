// Generates the Doc Hudson ("Fabulous Hudson Hornet #51") livery CanvasTexture.
// Layout on 1024x512 canvas:
//   Top half    (y: 0..255, v: 0.5..1.0): Side door & rear quarter ("FABULOUS HUDSON HORNET" + "51")
//   Bottom-left (x: 0..511, y: 256..511, u: 0..0.5, v: 0..0.5): Front fender ("TWIN H-POWER" + crest)
//   Bottom-right(x: 512..1023, y: 256..511, u: 0.5..1, v: 0..0.5): Roof ("51")
let cached = null;

export function hudsonTexture(Texture) {
  if (cached) return cached;
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, 1024, 512);

  // 1. Side door + rear quarter: "FABULOUS HUDSON / HORNET" + "51"
  ctx.save();
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';

  // Subtle arched "FABULOUS HUDSON"
  const topText = 'FABULOUS HUDSON';
  ctx.font = 'italic 900 54px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  const startX = 115, endX = 695, midX = (startX + endX) / 2;
  for (let i = 0; i < topText.length; i++) {
    const t = i / (topText.length - 1);
    const x = startX + t * (endX - startX);
    const arc = Math.sin(t * Math.PI);
    const y = 102 - arc * 26;
    const rot = (0.5 - t) * -0.22;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.lineWidth = 8;
    ctx.strokeStyle = '#07122b';
    ctx.strokeText(topText[i], 0, 0);
    ctx.fillStyle = '#f8f6ee';
    ctx.fillText(topText[i], 0, 0);
    ctx.restore();
  }

  // Bold gold "HORNET"
  ctx.font = 'italic 900 104px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  ctx.lineWidth = 10;
  ctx.strokeStyle = '#07122b';
  ctx.strokeText('HORNET', midX + 8, 174);
  const g = ctx.createLinearGradient(0, 125, 0, 220);
  g.addColorStop(0, '#ffe169');
  g.addColorStop(0.55, '#f6b221');
  g.addColorStop(1, '#d97e12');
  ctx.fillStyle = g;
  ctx.fillText('HORNET', midX + 8, 174);

  // Big "51" on the rear quarter
  ctx.font = 'italic 900 124px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  ctx.lineWidth = 11;
  ctx.strokeStyle = '#07122b';
  ctx.strokeText('51', 845, 146);
  ctx.fillStyle = g;
  ctx.fillText('51', 845, 146);
  ctx.restore();

  // 2. Front fender (bottom-left): "TWIN H-POWER" + Piston/Hornet crest
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'italic 800 34px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  ctx.lineWidth = 6;
  ctx.strokeStyle = '#07122b';
  ctx.strokeText('TWIN H-POWER', 245, 315);
  ctx.fillStyle = '#f8f6ee';
  ctx.fillText('TWIN H-POWER', 245, 315);

  // Circular Hornet crest
  const cx = 250, cy = 415, r = 56;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fillStyle = '#0a1633';
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = '#f6b221';
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(cx, cy, r - 12, 0, Math.PI * 2);
  ctx.fillStyle = '#d94816';
  ctx.fill();

  ctx.font = 'italic 900 40px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  ctx.fillStyle = '#ffe588';
  ctx.fillText('51', cx, cy + 2);
  ctx.restore();

  // 3. Roof (bottom-right): "51"
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'italic 900 175px Bahnschrift, "Arial Narrow", Impact, sans-serif';
  ctx.lineWidth = 14;
  ctx.strokeStyle = '#07122b';
  ctx.strokeText('51', 768, 386);
  const g2 = ctx.createLinearGradient(0, 300, 0, 470);
  g2.addColorStop(0, '#ffe169');
  g2.addColorStop(0.55, '#f6b221');
  g2.addColorStop(1, '#d97e12');
  ctx.fillStyle = g2;
  ctx.fillText('51', 768, 386);
  ctx.restore();

  const tex = new Texture(c);
  tex.needsUpdate = true;
  tex.anisotropy = 4;
  cached = tex;
  return tex;
}
