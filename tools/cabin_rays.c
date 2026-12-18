// Visibility and ambient occlusion for tools/build-cockpit.py.
#include <math.h>
#include <stdlib.h>
#include <string.h>
// Perspective raster: nearest triangle id per pixel. v = screen x, y, depth.
void raster(const float *v, const int *t, int nt, int W, int H, float *z, int *id) {
  for (int i = 0; i < nt; i++) {
    const float *a = v + 3 * t[3 * i], *b = v + 3 * t[3 * i + 1], *d = v + 3 * t[3 * i + 2];
    if (a[2] < .02f || b[2] < .02f || d[2] < .02f) continue;
    float A = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]);
    if (fabsf(A) < 1e-9f) continue;
    int x0 = fmaxf(0, floorf(fminf(a[0], fminf(b[0], d[0])))), x1 = fminf(W - 1, ceilf(fmaxf(a[0], fmaxf(b[0], d[0]))));
    int y0 = fmaxf(0, floorf(fminf(a[1], fminf(b[1], d[1])))), y1 = fminf(H - 1, ceilf(fmaxf(a[1], fmaxf(b[1], d[1]))));
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
      float px = x + .5f, py = y + .5f;
      float u = ((px - a[0]) * (d[1] - a[1]) - (py - a[1]) * (d[0] - a[0])) / A;
      float w = ((b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])) / A;
      if (u < -1e-4f || w < -1e-4f || u + w > 1.0001f) continue;
      float iz = (1 - u - w) / a[2] + u / b[2] + w / d[2];
      int k = y * W + x;
      if (iz > 1.f / .1f) continue;
      if (iz > z[k]) { z[k] = iz; id[k] = i; }
    }
  }
}
// Short-range ambient occlusion through a uniform grid.
void occlude(const float *P, const int *T, int nt, const float *V, const float *N, int nv,
             float reach, float cell, int rays, float *out) {
  float lo[3] = {1e9, 1e9, 1e9}, hi[3] = {-1e9, -1e9, -1e9};
  for (int i = 0; i < nt * 3; i++) for (int k = 0; k < 3; k++) {
    float q = P[3 * T[i] + k]; if (q < lo[k]) lo[k] = q; if (q > hi[k]) hi[k] = q;
  }
  int n[3]; for (int k = 0; k < 3; k++) n[k] = (int)((hi[k] - lo[k]) / cell) + 1;
  long cells = (long)n[0] * n[1] * n[2];
  int *start = calloc(cells + 1, sizeof(int)), *fill; int *items = 0;
  for (int pass = 0; pass < 2; pass++) {
    if (pass) {
      for (long c = 0; c < cells; c++) start[c + 1] += start[c];
      items = malloc(sizeof(int) * (start[cells] + 1));
      fill = malloc(sizeof(int) * cells); memcpy(fill, start, sizeof(int) * cells);
    }
    for (int i = 0; i < nt; i++) {
      int a[3], b[3];
      for (int k = 0; k < 3; k++) {
        float p = P[3 * T[3 * i] + k], q = P[3 * T[3 * i + 1] + k], r = P[3 * T[3 * i + 2] + k];
        a[k] = (int)((fminf(p, fminf(q, r)) - lo[k]) / cell); b[k] = (int)((fmaxf(p, fmaxf(q, r)) - lo[k]) / cell);
      }
      for (int z = a[2]; z <= b[2]; z++) for (int y = a[1]; y <= b[1]; y++) for (int x = a[0]; x <= b[0]; x++) {
        long c = ((long)z * n[1] + y) * n[0] + x;
        if (!pass) start[c + 1]++; else items[fill[c]++] = i;
      }
    }
  }
  for (int i = 0; i < nv; i++) {
    const float *nn = N + 3 * i; float t[3], b[3];
    float ax = fabsf(nn[0]) < .7f ? 1 : 0, ay = 1 - ax;
    t[0] = ay * nn[2]; t[1] = -ax * nn[2]; t[2] = ax * nn[1] - ay * nn[0];
    float l = sqrtf(t[0] * t[0] + t[1] * t[1] + t[2] * t[2]) + 1e-9f; for (int k = 0; k < 3; k++) t[k] /= l;
    b[0] = nn[1] * t[2] - nn[2] * t[1]; b[1] = nn[2] * t[0] - nn[0] * t[2]; b[2] = nn[0] * t[1] - nn[1] * t[0];
    float sum = 0;
    for (int r = 0; r < rays; r++) {
      float u = (r + .5f) / rays, ph = 2.39996323f * r + i * .7f, s = sqrtf(u), c = sqrtf(1 - u), d[3], o[3];
      for (int k = 0; k < 3; k++) { d[k] = s * cosf(ph) * t[k] + s * sinf(ph) * b[k] + c * nn[k]; o[k] = V[3 * i + k] + nn[k] * .003f + d[k] * .002f; }
      float best = reach; int last = -1;
      for (float m = 0; m < reach; m += cell * .5f) {
        int g[3], ok = 1; for (int k = 0; k < 3; k++) { g[k] = (int)floorf((o[k] + d[k] * m - lo[k]) / cell); if (g[k] < 0 || g[k] >= n[k]) ok = 0; }
        if (!ok) continue;
        long ci = ((long)g[2] * n[1] + g[1]) * n[0] + g[0]; if (ci == last) continue; last = ci;
        for (int q = start[ci]; q < start[ci + 1]; q++) {
          const int *f = T + 3 * items[q]; const float *A = P + 3 * f[0], *B = P + 3 * f[1], *C = P + 3 * f[2];
          float e1[3], e2[3], h[3], w[3], qv[3]; for (int k = 0; k < 3; k++) { e1[k] = B[k] - A[k]; e2[k] = C[k] - A[k]; w[k] = o[k] - A[k]; }
          h[0] = d[1] * e2[2] - d[2] * e2[1]; h[1] = d[2] * e2[0] - d[0] * e2[2]; h[2] = d[0] * e2[1] - d[1] * e2[0];
          float det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]; if (fabsf(det) < 1e-12f) continue; det = 1 / det;
          float uu = det * (w[0] * h[0] + w[1] * h[1] + w[2] * h[2]); if (uu < 0 || uu > 1) continue;
          qv[0] = w[1] * e1[2] - w[2] * e1[1]; qv[1] = w[2] * e1[0] - w[0] * e1[2]; qv[2] = w[0] * e1[1] - w[1] * e1[0];
          float vv = det * (d[0] * qv[0] + d[1] * qv[1] + d[2] * qv[2]); if (vv < 0 || uu + vv > 1) continue;
          float tt = det * (e2[0] * qv[0] + e2[1] * qv[1] + e2[2] * qv[2]); if (tt > .0005f && tt < best) best = tt;
        }
        if (best < m) break;
      }
      sum += best >= reach ? 1 : sqrtf(best / reach);
    }
    out[i] = sum / rays;
  }
  free(start); free(items); free(fill);
}
