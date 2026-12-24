// Generates the Doc Hudson ("Fabulous Hudson Hornet #51") livery CanvasTexture.
// UV layout (Three.js flipY=true -> top of canvas is v=1, bottom is v=0):
//   [0] Door panel        u: 0.00..1.00, v: 0.50..1.00 (canvas x: 0..1024, y: 0..256)
//   [1] Rear quarter 51   u: 0.00..0.48, v: 0.00..0.48 (canvas x: 0..492,  y: 266..512)
//   [2] Twin H-Power      u: 0.50..0.75, v: 0.00..0.24 (canvas x: 512..768, y: 389..512)
//   [3] Hornet Crest      u: 0.50..0.75, v: 0.25..0.49 (canvas x: 512..768, y: 261..384)
//   [4] Roof brow 51      u: 0.76..1.00, v: 0.25..0.49 (canvas x: 778..1024, y: 261..384)
//   [5] Roof rail Hornet  u: 0.76..1.00, v: 0.00..0.24 (canvas x: 778..1024, y: 389..512)
let cached = null;

function goldGrad(ctx, y0, y1) {
  const g = ctx.createLinearGradient(0, y0, 0, y1);
  g.addColorStop(0, '#ffe85c');
  g.addColorStop(0.55, '#f7b916');
  g.addColorStop(1, '#e0860c');
  return g;
}

function boldText(ctx, text, x, y, fill, stroke = '#050e24', lw = 14) {
  ctx.lineWidth = lw;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = stroke;
  ctx.strokeText(text, x + 3, y + 3);
  ctx.strokeText(text, x, y);
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
}

export function hudsonTexture(Texture) {
  if (cached) return cached;
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, 1024, 512);

  const font = 'Impact, "Arial Black", "Segoe UI Black", sans-serif';

  // [0] Door panel: giant sweeping "F" + bold "ABULOUS HUDSON" + huge gold "HORNET"
  ctx.save();
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';

  // Giant signature "F" sweeping down beside HORNET
  ctx.save();
  ctx.translate(92, 136);
  ctx.transform(1, 0, -0.22, 1, 0, 0);
  ctx.font = `900 228px ${font}`;
  boldText(ctx, 'F', 0, 0, '#ffffff', '#050e24', 18);
  ctx.restore();

  // Heavy arched "ABULOUS HUDSON"
  const rest = 'ABULOUS HUDSON';
  ctx.font = `italic 900 84px ${font}`;
  const startX = 185, endX = 960;
  for (let i = 0; i < rest.length; i++) {
    const t = i / (rest.length - 1);
    const x = startX + t * (endX - startX);
    const arc = Math.sin(t * Math.PI);
    const y = 78 - arc * 28;
    const rot = (t - 0.5) * 0.16;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    boldText(ctx, rest[i], 0, 0, '#ffffff', '#050e24', 13);
    ctx.restore();
  }

  // Huge bold gold "HORNET" tucked under ABULOUS HUDSON
  ctx.font = `italic 900 158px ${font}`;
  boldText(ctx, 'HORNET', 575, 178, goldGrad(ctx, 105, 248), '#050e24', 18);
  ctx.restore();

  // [1] Rear quarter "51" (full-height bold block)
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `italic 900 236px ${font}`;
  boldText(ctx, '51', 246, 392, goldGrad(ctx, 280, 495), '#050e24', 20);
  ctx.restore();

  // [2] Front fender shoulder "TWIN H-POWER"
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `italic 900 36px ${font}`;
  boldText(ctx, 'TWIN H-POWER', 640, 452, '#ffffff', '#050e24', 8);
  ctx.restore();

  // [3] Checkered flag & gold crest (x: 512..768, y: 261..384)
  ctx.save();
  const cx = 640, cy = 322, r = 44;
  ctx.fillStyle = '#f8f6ee';
  ctx.strokeStyle = '#050e24';
  ctx.lineWidth = 5;
  for (const dir of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(cx + dir * (r - 6), cy - 17);
    ctx.lineTo(cx + dir * (r + 38), cy - 24);
    ctx.lineTo(cx + dir * (r + 24), cy + 17);
    ctx.lineTo(cx + dir * (r - 6), cy + 15);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fillStyle = '#0b193a';
  ctx.fill();
  ctx.lineWidth = 7;
  ctx.strokeStyle = '#f7b916';
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(cx, cy, r - 11, 0, Math.PI * 2);
  ctx.fillStyle = '#e04212';
  ctx.fill();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `italic 900 34px ${font}`;
  ctx.fillStyle = '#ffec8a';
  ctx.fillText('51', cx, cy + 2);
  ctx.restore();

  // [4] Roof brow "51"
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `italic 900 106px ${font}`;
  boldText(ctx, '51', 901, 324, goldGrad(ctx, 270, 375), '#050e24', 12);
  ctx.restore();

  // [5] Roof rail "HUDSON HORNET"
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `italic 900 30px ${font}`;
  boldText(ctx, 'HUDSON HORNET', 901, 452, '#ffffff', '#050e24', 7);
  ctx.restore();

  const tex = new Texture(c);
  tex.needsUpdate = true;
  tex.anisotropy = 4;
  cached = tex;
  return tex;
}

// Builds a solid dished steelie wheel (keeping the car's exact tyre triangles)
// specifically for the Aston Martin DB5 when Doc Hudson livery is active.
export function hudsonWheelGeometry(wheelGeo, { Geometry, Attribute }) {
  const posAttr = wheelGeo.attributes.position;
  const nrmAttr = wheelGeo.attributes.normal;
  const finAttr = wheelGeo.attributes.finish;
  const idxAttr = wheelGeo.index;
  const posArr = posAttr.array;
  const nrmArr = nrmAttr.array;
  const finArr = finAttr.array;
  const idxArr = idxAttr.array;
  const nrmScale = nrmArr instanceof Float32Array ? 1 : 1 / 32767;

  const outPos = [], outNrm = [], outFin = [], outIdx = [];
  const remap = new Map();

  // 1. Copy all tyre (mat === 6) triangles unchanged
  for (let i = 0; i < idxArr.length; i += 3) {
    const a = idxArr[i], b = idxArr[i + 1], c = idxArr[i + 2];
    if (finArr[a * 2] !== 6 && finArr[b * 2] !== 6 && finArr[c * 2] !== 6) continue;
    for (const v of [a, b, c]) {
      let ni = remap.get(v);
      if (ni === undefined) {
        ni = outPos.length / 3;
        remap.set(v, ni);
        outPos.push(posArr[v * 3], posArr[v * 3 + 1], posArr[v * 3 + 2]);
        outNrm.push(nrmArr[v * 3] * nrmScale, nrmArr[v * 3 + 1] * nrmScale, nrmArr[v * 3 + 2] * nrmScale);
        outFin.push(finArr[v * 2], finArr[v * 2 + 1]);
      }
      outIdx.push(ni);
    }
  }

  // 2. Lathe-revolve classic Doc Hudson chrome dog-dish hubcap + red outer ring
  const segs = 48;
  // Profile: [x, r, mat, occ]
  const profile = [
    [-0.088, 0.203, 15, 160], // Inner barrel
    [ 0.086, 0.203, 15, 225], // Red outer pinstripe ring
    [ 0.093, 0.197, 15, 245],
    [ 0.092, 0.189, 15, 245],
    [ 0.088, 0.186,  5, 240], // Chrome rim lip
    [ 0.068, 0.168,  5, 230],
    [ 0.060, 0.152,  5, 215], // Concentric ribbed rings
    [ 0.066, 0.144,  5, 235],
    [ 0.062, 0.134,  5, 215],
    [ 0.069, 0.126,  5, 240],
    [ 0.066, 0.116,  5, 225],
    [ 0.082, 0.098,  5, 245], // Smooth convex chrome dog-dish dome
    [ 0.091, 0.068,  5, 252],
    [ 0.096, 0.026,  5, 255],
    [ 0.097, 0.023, 15, 255], // Small red center emblem
    [ 0.099, 0.000, 15, 255],
  ];

  const base = outPos.length / 3;
  for (let p = 0; p < profile.length; p++) {
    const [x, r, mat, occ] = profile[p];
    const [px, pr] = profile[Math.max(0, p - 1)];
    const [nx, nr] = profile[Math.min(profile.length - 1, p + 1)];
    const dx = nx - px, dr = nr - pr;
    const len = Math.hypot(dx, dr) || 1;
    // Outward normal in (x, r) plane
    const tx = -dr / len, tr = dx / len;
    for (let s = 0; s < segs; s++) {
      const th = (s / segs) * Math.PI * 2;
      const cy = Math.cos(th), sz = Math.sin(th);
      outPos.push(x, r * cy, r * sz);
      outNrm.push(tx, tr * cy, tr * sz);
      outFin.push(mat, occ);
    }
  }
  for (let p = 0; p < profile.length - 1; p++) {
    for (let s = 0; s < segs; s++) {
      const s1 = (s + 1) % segs;
      const i0 = base + p * segs + s;
      const i1 = base + p * segs + s1;
      const i2 = base + (p + 1) * segs + s;
      const i3 = base + (p + 1) * segs + s1;
      outIdx.push(i0, i2, i1, i1, i2, i3);
    }
  }

  const g = new Geometry();
  g.setAttribute('position', new Attribute(new Float32Array(outPos), 3));
  g.setAttribute('normal', new Attribute(new Float32Array(outNrm), 3));
  g.setAttribute('finish', new Attribute(new Uint8Array(outFin), 2));
  g.setIndex(new Attribute(new Uint32Array(outIdx), 1));
  g.computeBoundingSphere?.();
  return g;
}

// Builds the signature Hudson Hornet arched front grille cover (recessed black
// backing + chrome arch, horizontal bars, A-frame center struts & red crest)
// sized for the Aston Martin DB5 front opening (x:±0.45, y:0.36..0.57, z:-2.22).
export function hudsonGrilleGeometry({ Geometry, Attribute }) {
  const pos = [], nrm = [], fin = [], idx = [];

  function pushVert(x, y, z, nx, ny, nz, mat, occ = 235) {
    const i = pos.length / 3;
    pos.push(x, y, z);
    nrm.push(nx, ny, nz);
    fin.push(mat, occ);
    return i;
  }

  // Helper: swept cylindrical tube along 3D polyline
  function addTube(pts, r, mat, segs = 10) {
    const base = pos.length / 3;
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i];
      const prev = pts[Math.max(0, i - 1)];
      const next = pts[Math.min(pts.length - 1, i + 1)];
      let tx = next[0] - prev[0], ty = next[1] - prev[1], tz = next[2] - prev[2];
      const tl = Math.hypot(tx, ty, tz) || 1;
      tx /= tl; ty /= tl; tz /= tl;
      // Pick reference up vector not parallel to tangent
      let ux = 0, uy = Math.abs(ty) > 0.9 ? 0 : 1, uz = Math.abs(ty) > 0.9 ? 1 : 0;
      let bx = ty * uz - tz * uy, by = tz * ux - tx * uz, bz = tx * uy - ty * ux;
      const bl = Math.hypot(bx, by, bz) || 1;
      bx /= bl; by /= bl; bz /= bl;
      ux = by * tz - bz * ty; uy = bz * tx - bx * tz; uz = bx * ty - by * tx;
      for (let s = 0; s < segs; s++) {
        const a = (s / segs) * Math.PI * 2;
        const ca = Math.cos(a), sa = Math.sin(a);
        const nx = bx * ca + ux * sa, ny = by * ca + uy * sa, nz = bz * ca + uz * sa;
        pushVert(p[0] + r * nx, p[1] + r * ny, p[2] + r * nz, nx, ny, nz, mat, 245);
      }
    }
    for (let i = 0; i < pts.length - 1; i++) {
      for (let s = 0; s < segs; s++) {
        const s1 = (s + 1) % segs;
        const i0 = base + i * segs + s, i1 = base + i * segs + s1;
        const i2 = base + (i + 1) * segs + s, i3 = base + (i + 1) * segs + s1;
        idx.push(i0, i1, i2, i1, i3, i2);
      }
    }
  }

  // 1. Recessed matte-black grille backing (covers DB5 silver mesh)
  const archN = 24;
  const backBase = pos.length / 3;
  for (let i = 0; i <= archN; i++) {
    const t = (i / archN) * 2 - 1; // -1..1
    const x = t * 0.445;
    const z = -2.212 + 0.032 * t * t;
    const yTop = 0.365 + 0.195 * Math.sqrt(Math.max(0, 1 - t * t));
    pushVert(x, 0.360, z, 0, 0, -1, 3, 90);
    pushVert(x, yTop, z, 0, 0, -1, 3, 90);
  }
  for (let i = 0; i < archN; i++) {
    const b0 = backBase + i * 2, t0 = b0 + 1, b1 = b0 + 2, t1 = b0 + 3;
    idx.push(b0, t0, b1, b1, t0, t1);
  }

  // 2. Chrome outer upper arch
  const archPts = [];
  for (let i = 0; i <= archN; i++) {
    const t = (i / archN) * 2 - 1;
    archPts.push([t * 0.452, 0.365 + 0.200 * Math.sqrt(Math.max(0, 1 - t * t)), -2.226 + 0.034 * t * t]);
  }
  addTube(archPts, 0.015, 5);

  // 3. Chrome lower bar
  const lowPts = [];
  for (let i = 0; i <= 16; i++) {
    const t = (i / 16) * 2 - 1;
    lowPts.push([t * 0.452, 0.365, -2.228 + 0.034 * t * t]);
  }
  addTube(lowPts, 0.014, 5);

  // 4. Chrome middle horizontal bar
  const midPts = [];
  for (let i = 0; i <= 16; i++) {
    const t = (i / 16) * 2 - 1;
    midPts.push([t * 0.38, 0.448 + 0.012 * (1 - t * t), -2.230 + 0.028 * t * t]);
  }
  addTube(midPts, 0.012, 5);

  // 5. Signature inverted-V / A-frame center chrome struts
  addTube([[-0.115, 0.365, -2.228], [-0.055, 0.460, -2.232], [-0.018, 0.556, -2.228]], 0.012, 5);
  addTube([[ 0.115, 0.365, -2.228], [ 0.055, 0.460, -2.232], [ 0.018, 0.556, -2.228]], 0.012, 5);

  // 6. Center chrome badge boss + red Hudson triangle emblem
  const cx = 0, cy = 0.555, cz = -2.234;
  const rBase = pos.length / 3;
  pushVert(cx, cy + 0.004, cz - 0.012, 0, 0, -1, 15, 255);
  for (let s = 0; s < 12; s++) {
    const a = (s / 12) * Math.PI * 2;
    pushVert(cx + 0.022 * Math.cos(a), cy + 0.028 * Math.sin(a), cz - 0.004, Math.cos(a) * 0.3, Math.sin(a) * 0.3, -0.9, 15, 245);
  }
  for (let s = 0; s < 12; s++) idx.push(rBase, rBase + 1 + ((s + 1) % 12), rBase + 1 + s);

  const g = new Geometry();
  g.setAttribute('position', new Attribute(new Float32Array(pos), 3));
  g.setAttribute('normal', new Attribute(new Float32Array(nrm), 3));
  g.setAttribute('finish', new Attribute(new Uint8Array(fin), 2));
  g.setIndex(new Attribute(new Uint32Array(idx), 1));
  g.computeBoundingSphere?.();
  return g;
}
