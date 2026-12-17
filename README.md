# VYRO — After Hours

WebGL driving game featuring the 2024 Porsche 911 GT3 RS Weissach (`911 GT3 RS`), full raytracing/reflections, drifting & chassis physics, and 2-player **Private drive** Co-op.

## Deploy on Vercel (Best Performance / Global CDN)
1. Import this GitHub repository in Vercel (framework preset: **Other**, build command: empty, output directory: `.`).
2. To make online **Private drive (Co-op)** rooms work reliably across serverless regions, open your Vercel project → **Storage** → **Browse Marketplace** → add free **Upstash for Redis**. Vercel sets `KV_REST_API_URL` / `KV_REST_API_TOKEN` automatically and `api/drive.js` picks them up.

## Deploy on Render (Zero Database Setup)
- **Runtime:** Python 3
- **Build Command:** *(leave empty)*
- **Start Command:** `python server.py`

## Run Locally / Wi-Fi LAN Co-op
```bash
python server.py
```
Then open `http://127.0.0.1:8000/` (or the printed Wi-Fi IP for another device on the same network).
