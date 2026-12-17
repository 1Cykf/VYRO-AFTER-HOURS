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

## Free Roam and Drift

Press Esc, select Free Roam or Drift and choose one of six starts on the original 24 km alpine road. The road restarts at Lago di Sera when you reach Punta Stella. Solo traffic follows your settings. Private drives use the original two-car road simulation without AI traffic.

On open stretches the pass eases its bends by up to 8 m sideways so the car can hold a line; no bend is tighter than before, and bridges, tunnels, villages and the Lago di Sera start keep their surveyed alignment.

Drift uses tighter linked bends across all six alpine sections in solo and private drives. Bridges, tunnels and village streets keep their original alignment. Leaving Drift restores the standard pass.

Drift awards points for moving sideways with rear tyre slip. Link slides within 1.1 seconds to keep building a multiplier up to 5x. A collision or recovery breaks the chain. Starting a new section from the menu resets the score.

For two players, open Private drive, choose Mode and Start before creating an invitation, then share the code. Use Change section to travel independently or Regroup to return to your partner.

The earlier city playgrounds remain available under Open street grid and Open skid pad. The grid supports unrestricted turns and uses a separate simplified renderer.

Run the tests with `node --test district.test.js`. To exercise the Python server, start it with `python server.py --port 8220` and set `TEST_LOCAL=1` before running the tests.

## Free Roam bypasses and vehicle condition

From the Lago di Sera start in Free Roam, slow down for the four-way junction 88 metres ahead. Turn left across Ponte del Lago to reach Via Marina, or turn right through Galleria Est to reach Corso Alto. The two areas add about 10 km of roads, with cross streets and outer loops. Follow the turquoise roads on the minimap. Cruise works on the pass, and you steer manually on the side roads.

Choose Free Roam and open Bypasses to start at the junction approach, Via Marina or Corso Alto. Farther up the pass there are 29 bypasses. Each is a single side road that forks off and rejoins the main road, so a fork never offers more than two ways; the HUD names the side and confirms the main road continues ahead. Private Free Roam uses the same roads. Both players should refresh after updating the game.

Stop and press G or choose Exit car in the pause menu on the alpine road. Walk with W/S, turn with A/D, drag to look around and hold Space to run. The road streams around the parked car, so walking is limited to 115 metres along the road in either direction. Follow the arrow and press G near the car to get in, or press R to return immediately. In a private drive the other player sees your parked car. Some branches are scenic alternatives and take longer.

The car diagram above the speedometer faces forward. Each wheel shows remaining condition based on damage and pressure. The body and engine show remaining condition. The brake reading shows available braking after heat fade and the hottest rotor temperature. Press R or tap Repair after damage.

## Traffic

Traffic slows for bends ahead and keeps a safe gap. When a car or crash blocks its lane, the driver stops, indicates and goes round once the oncoming lane is clear. If you drive at a car in its lane, it flashes its headlights, sounds the horn, pulls to the edge and brakes. Crashed or emergency-stopped cars show hazard lights. Traffic holds its speed while you overtake and moves over for faster cars behind.

The driving decisions live in `assets/traffic-ai.js`. Run its tests with `node --test traffic-ai.test.js`.

## Pickups and off-roaders

The garage has three trucks after the sports cars: RAM 1500 TRX, Ford F-150 Raptor R and Brabus G700 Obsidian. They use car slots 0–2 (`models/ram-trx.car`, `models/raptor-r.car`, `models/g700.car`, each with a `-lite` version for traffic, mirrors and the other player's car). In the in-car view the trucks show their own modelled cabin.

Models are converted from GLB or binary FBX with:

```bash
CAR_SOURCES=/path/to/sources python3 tools/convert-car.py all
```

Per-car settings (source file, wheelbase, which source materials become paint, glass, lamps, tyres and so on) are at the top of `tools/convert-car.py`. Preview sheets go to `tools/previews/`. Files whose vertices reach past ±2.73 m are written in the wider `.car` variant (positions ÷ 10000).

### Model credits

- Mercedes-Benz AMG BRABUS G700 (The Obsidian) by Echoo on Sketchfab, licensed CC Attribution-NonCommercial-NoDerivs. The licence does not allow sharing modified versions, and the converted file is one, so do not publish or deploy it without the author's permission.
- 2021 RAM 1500 TRX and 2024 Ford F-150 Raptor R: add the author and licence from each model's Sketchfab page.
