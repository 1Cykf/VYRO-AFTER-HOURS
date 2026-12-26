# VYRO — After Hours

## Bay Expressway

In a solo drive, follow the green **E 52** signs: the exit leaves the bridge 1.8 miles from the start of Autumn Valley, on the right, and a tunnel leads to the highway. You can also choose **Pause → Route map → Bay Expressway**. The straight 52-mile route runs from Harbour East to Skyline Bay. Traffic travels in the same direction. At the orange merge signs, move into either centre lane before the outer lanes taper away.

Open **Route map** again to start from any of the six districts or return to Autumn Valley or Sakura Pass. The mini-map shows **No signal** from the turn-off until you leave the tunnel, and again in the tunnel at the far end. After the chequered finish line, the road carries on through a tunnel to the start of Autumn Valley. Choose **Restart** to drive the highway again. In a private drive the exit is closed and the highway stops at the finish line.

In **Pause → Private drive**, the host can choose **Bay Expressway** under **Route** and pick a starting district. Both drivers use the host’s sky settings and room clock. Private drives keep the road clear of AI traffic.

The expressway cycles through daylight, sunset, night and dawn every six minutes by default. Under **F3 → World**, change **Highway day length** to 6, 20 or 60 minutes, or choose **Fixed sky** for the original sky setting. **Start time** sets the hour for the cycle. The separate **Day length** control applies to the mountain roads.

## Immersion controls

Choose **Pause → Change car** to select a vehicle and paint. Choose **Customise** for wheels, trim and tuning.

Open **F3** while driving, or choose **Immersion** in Settings. The Driving, Garage, World and Presets tabs save locally. **F2** opens keyboard and controller bindings, traction strength, steering response and vibration.

| Default | Action |
| --- | --- |
| F2 | Open keyboard and controller settings |
| F3 | Open immersion settings while driving |
| Right Shift | Hold clutch in Clutch manual mode. Press the accelerator while holding the clutch to restart after stalling. |
| Z / X | Shift down / up. In Clutch manual, depress the clutch first. |
| W + S | Launch control in first gear at rest. Release S to launch. |
| G | Walk or enter the car on the mountain road |
| F4 | Play or exit the last 20 seconds of a solo mountain drive |
| F6 | Refuel while stopped |

Fuel simulation starts off. On the pass, stop on either shoulder within 24 m of a kilometre marker. F6 gives a small roadside reserve if the tank is below one litre away from fuel stops.

For a wheel exposed as a Gamepad, centre the wheel and release the pedals. Select **F2 → Feedback → Calibrate**, then assign both steering directions, the pedals and buttons under Controller. The game uses browser dual rumble where available. It does not send directional steering torque.

The replay records player motion, with the live scene for scenery and traffic. The weather effects include screen-space snow and fog. Door, plate and exhaust locations are estimates on the shared car formats. Build presets are local and do not sync to other players.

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

## The road

You drive one 24 km alpine road that comes round to the start again, so you can keep going. Press Esc and open Route map to start from any of the six sections, your saved drive or the torii road. Solo traffic follows your settings. Private drives have two cars and no AI traffic, and the road comes round to the start there too.

On open stretches the pass eases its bends by up to 8 m sideways so the car can hold a line; no bend is tighter than before, and bridges, tunnels, villages and the Lago di Sera start keep their surveyed alignment.

There are four forks: Sakura Pass, the Bay Expressway, Aurora Pass and the Furka Pass. On the first suspension bridge, keep right under the torii gates and go through the tunnel to reach Sakura Pass, which has its own bends and scenery. The map shows "No signal" from the torii turn until you leave the tunnel on the far side.

For Aurora Pass, follow the **R 66** signs: the exit is on the right of the long bridge past San Luca, 5.6 miles from the start of Autumn Valley. A tunnel leads to 11.2 miles of night road under the northern lights, past lava fields and basalt cliffs. A second tunnel at the far end brings you back to the start of Autumn Valley. You can also choose **Pause → Route map → Aurora Pass**.

For the Furka Pass in Switzerland, follow the blue **19** signs: the exit is on the right of the high bridge 7 miles from the start of Autumn Valley. A tunnel comes out at Gletsch, where six hairpins climb to the Hotel Belvédère beside the Rhône Glacier. The road goes on over the summit at 2,429 m and down past Tiefenbach to Realp, 9.3 miles in all, and a second tunnel brings you back to the start of Autumn Valley. You can also choose **Pause → Route map → Furka Pass**.

For two players, open Private drive, choose a car and a start before creating an invitation, then share the code. Use Regroup in the pause menu to return to your partner. Both players should refresh after updating the game.

Run the tests with `node --test`; they live in `tests/`. To exercise the Python server, start it with `python server.py --port 8220` and set `TEST_LOCAL=1` before running the tests.

## Walking and vehicle condition

Stop and press G or choose Exit car in the pause menu on the alpine road. Walk with W/S, turn with A/D, drag to look around and hold Space to run. The road streams around the parked car, so walking is limited to 115 metres along the road in either direction. Follow the arrow and press G near the car to get in, or press R to return immediately. In a private drive the other player sees your parked car. The doors stay shut when you get out.

A racer sits at the wheel of your car in every outside view and leaves the seat empty when you get out. The model is built in `assets/racer.js`; its trim takes the colour of the car. In a private drive the other player's car has a racer too, whose hands follow their steering. The middle of the GT3 RS steering wheel is built in `assets/porsche-wheel.js`; its rim and paddles come from the car's scan. The Koenigsegg One:1's wheel, vents, instrument hood and centre stack are built in `assets/koenigsegg-cabin.js`.

The cabins in `models/*-cockpit.bin` come from the cars' scans. After building one, run the tools that finish it, in this order:

- Cars from zip files: `tools/fit-mirrors.py`, then `tools/fit-wheels.py`, which seats the steering wheel and the map screen and trims the G63, Trans Am and Land Cruiser with `tools/cabin_trim.py`.
- Cars from GLB files: `tools/fit-glb-mirrors.py`, which makes both door mirrors live and turns the inside mirror to the driver.

Inside the car you can look up to 45 degrees to each side. Outside, the camera still goes all the way round.

The car diagram above the speedometer faces forward. Each wheel shows remaining condition based on damage and pressure. The body and engine show remaining condition. The brake reading shows available braking after heat fade and the hottest rotor temperature. Press R or tap Repair after damage.

## Traffic

Traffic slows for bends ahead and keeps a safe gap. When a car or crash blocks its lane, the driver stops, indicates and goes round once the oncoming lane is clear. If you drive at a car in its lane, it flashes its headlights, sounds the horn, pulls to the edge and brakes. Crashed or emergency-stopped cars show hazard lights. Traffic holds its speed while you overtake and moves over for faster cars behind.

The driving decisions live in `assets/traffic-ai.js`. Run its tests with `node --test tests/traffic-ai.test.js`.

## Pickups and off-roaders

The garage has three trucks after the sports cars: RAM 1500 TRX, Ford F-150 Raptor R and Brabus G700 Obsidian. They use car slots 0–2 (`models/ram-trx.car`, `models/raptor-r.car`, `models/g700.car`, each with a `-lite` version for traffic, mirrors and the other player's car). In the in-car view the trucks show their own modelled cabin.

Models are converted from GLB or binary FBX with:

```bash
CAR_SOURCES=/path/to/sources python3 tools/convert-car.py all
```

Per-car settings (source file, wheelbase, which source materials become paint, glass, lamps, tyres and so on) are at the top of `tools/convert-car.py`. Preview sheets go to `tools/previews/`. Files whose vertices reach past ±2.73 m are written in the wider `.car` variant (positions ÷ 10000).

### Music credits

The songs play one after another and loop. Both artists allow their music in games.

- Carpathian Skyline, Transcendental, Outlaws, Disintegration, Apocalypse, Metropolis, Broken Hopes, Frozen Dreams, Waterway, Don't Give Up and Way by [displaced777](https://playa777.itch.io/free-phonk-wave-game-music), from the album Nostalgia Ocean. Changed: compressed.
- Phonk 2 Awooga: [Music by Seal](https://seal-walrus.itch.io/phonk-bakcground-music). Changed: compressed and made louder. May not be sold or shared on its own.

### Model credits

- Mercedes-Benz AMG BRABUS G700 (The Obsidian) by Echoo on Sketchfab, licensed CC Attribution-NonCommercial-NoDerivs. The licence does not allow sharing modified versions, and the converted file is one, so do not publish or deploy it without the author's permission.
- [Koenigsegg Jesko Spear](https://sketchfab.com/3d-models/koenigsegg-jesko-spear-641a8cf111694ad4a49a8b191dbf8694) by MattDoesBlender, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted, simplified, interior materials and mirror added.
- [2016 Dodge Viper ACR](https://sketchfab.com/3d-models/2016-dodge-viper-acr-f9849ec2069343f4a7fafbc94f5e80c0) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified.
- [2020 Chevrolet Corvette C8 Stingray Convertible](https://sketchfab.com/3d-models/2020-chevrolet-corvette-c8-stingray-convertible-01d63aa7013347acbfa62bc00e0b2df6), [1989 Ferrari F40 LM](https://sketchfab.com/3d-models/1989-ferrari-f40-lm-8f67f3c0bbcc4e7084ee7f49cab9c7db) and [2014 Lamborghini Veneno Roadster](https://sketchfab.com/3d-models/2014-lamborghini-veneno-roadster-73aa3eac51fc4b59a51a5cca0eb24b01) by Ddiaz Design, licensed CC Attribution 4.0. Changed: converted and simplified.
- [2020 Bugatti Bolide Concept](https://sketchfab.com/3d-models/2020-bugatti-bolide-concept-658684653b154ffba72d5f9511312ca8), [2013 Pagani Zonda Revolucion](https://sketchfab.com/3d-models/2013-pagani-zonda-revolucion-1ca0266a0a8748a5a6e0cf5170988f15), [2019 Ford GT Heritage Edition](https://sketchfab.com/3d-models/2019-ford-gt-heritage-edition-87f4cb30e5df4fc2bc3827c3a856bf88), [1964 Aston Martin DB5 Vantage](https://sketchfab.com/3d-models/1964-aston-martin-db5-vantage-dc926ee59c5b4556a7a0c05e39e22077), [2022 Aston Martin Valkyrie Spider](https://sketchfab.com/3d-models/2022-aston-martin-valkyrie-spider-7b09a2f8593346a5be90e8956e0fe952) and [2026 Aston Martin Valhalla](https://sketchfab.com/3d-models/2026-aston-martin-valhalla-deeba86cc31e47de90237cafdf2be348) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [2023 Hennessey Venom F5 Revolution Coupe](https://sketchfab.com/3d-models/2023-hennessey-venom-f5-revolution-coupe-b5675bf0a6244177884f31cf0996527f), [2018 Hennessey The Exorcist Camaro ZL1](https://sketchfab.com/3d-models/2018-hennessey-the-exorcist-camaro-zl1-a0d1b13a7e3a4fdd9eea0bbec25c52ab), [2018 Ford Mustang GT](https://sketchfab.com/3d-models/2018-ford-mustang-gt-75509e00007b462b9b77cb02759c2478), [2025 Ford Mustang GTD](https://sketchfab.com/3d-models/2025-ford-mustang-gtd-754d0865531a4ce6a5872afa9bac74ec), [2025 BMW M4 GT3 EVO](https://sketchfab.com/3d-models/2025-bmw-m4-gt3-evo-g82-113f83dd87064697a5ec2511d280b9d5) and [2025 BMW M4 Competition](https://sketchfab.com/3d-models/2025-bmw-m4-competition-f8141ecd755547989c9209784b71ad43) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [Cadillac Eldorado 1968 Fleetwood](https://sketchfab.com/3d-models/cadillac-eldorado-1968-mk4-fleetwood-dfc0b098e3e6452085addc691cefd03c) by panderlaike_design and [Cadillac El Dorado Biarritz](https://sketchfab.com/3d-models/cadillac-el-dorado-biarritz-wwwvecarzcom-8f9c9f633b94488a877cc1fbe3ef2126) by vecarz, licensed CC Attribution 4.0. Changed: converted and simplified, live gauges and mirrors added, the 1968 cabin coloured and completed.
- [2022 Ferrari Daytona SP3](https://sketchfab.com/3d-models/2022-ferrari-daytona-sp3-36f271240bfd47d9aca48c2903703d6e) and [2016 Pandem Nissan GT-R R35](https://sketchfab.com/3d-models/2016-pandem-nissan-gtr-r35-v2-with-duck-tail-36a14a2f306d4155995fdb76c532bbb0) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [2020 McLaren GT](https://sketchfab.com/3d-models/2020-mclaren-gt-9f4142ea7e8543bcb06210a61ad8730c), [2021 McLaren Elva](https://sketchfab.com/3d-models/2021-mclaren-elva-78ea2fa33dcc4b86960304be7778dfbe), [2020 McLaren Speedtail](https://sketchfab.com/3d-models/2020-mclaren-speedtail-f2364571602342e798b98f8fee14e2ed), [2019 McLaren Senna](https://sketchfab.com/3d-models/2019-mclaren-senna-6924eb7b4dde44b19d87c8c31edc74b4) by Ddiaz Design and [GMC Yukon](https://sketchfab.com/3d-models/gmc-yukon-9a1c79b582aa493c80cc09e17275b4c6) by brayaj691, licensed CC Attribution 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [2000 Lamborghini Diablo GT](https://sketchfab.com/3d-models/2000-lamborghini-diablo-gt-adf40447a32c49e9a382a56bc5c89797), [2022 McLaren 765LT](https://sketchfab.com/3d-models/2022-mclaren-765lt-7c1940823fe94e05b7ced7de8ff9fe48), [2019 Volkswagen ID.R](https://sketchfab.com/3d-models/2019-volkswagen-id-r-8b6e7ee0ca0e42ce8f6413935d50d137), [2025 Volkswagen Golf R](https://sketchfab.com/3d-models/2025-volkswagen-golf-r-d1a0e38cbb2b4cb3b0da13c2ccdcf730), [2022 Audi RS e-tron GT](https://sketchfab.com/3d-models/2022-audi-rs-e-tron-gt-e5b032ec99bc44be9f31761c574fe4c2), [2021 Audi R8 Green Hell Edition](https://sketchfab.com/3d-models/2021-audi-r8-green-hell-edition-8ab3e0f5f18b46508fd9caefbf0f9b33), [2020 Audi RS7 Sportback](https://sketchfab.com/3d-models/2020-audi-rs7-sportback-172b9cb92b704c31b9212ab0dc649bb5), [2024 GMC Sierra 1500 AT4X](https://sketchfab.com/3d-models/2024-gmc-sierra-1500-at4x-41d0b29e3d2f4854a9b6349ccf918a1e), [2024 GMC Hummer EV SUV](https://sketchfab.com/3d-models/2024-gmc-hummer-ev-suv-7cd584fc9ba54acd9002d4286a08e419) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [2021 Mercedes-Benz S-Class Maybach](https://sketchfab.com/3d-models/2021-mercedes-benz-s-class-maybach-53c739ff5512413e8d6c373c65b95047) by Ddiaz Design, licensed CC Attribution-NonCommercial 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [2025 Lamborghini Urus SE](https://sketchfab.com/3d-models/2025-lamborghini-urus-se-cc113385b7e34481af5e50a2fb8b6b2e), [2017 McLaren 720S](https://sketchfab.com/3d-models/2017-mclaren-720s-738727995dd7489086975659fe852637) by Ddiaz Design, licensed CC Attribution 4.0. Changed: converted and simplified, live gauges and mirrors added.
- [1963 Jaguar E-Type (XK-E) Series 1 4.2](https://sketchfab.com/3d-models/1963-jaguar-e-type-xk-e-series-1-42-d526aafcb857434284b1a432993a77cf), [2015 Jaguar F-Type R Coupe](https://sketchfab.com/3d-models/2015-jaguar-f-type-r-coupe-9d3263913f6f4e47aabba4a3dab74c1f), [1992 Jaguar XJ220](https://sketchfab.com/3d-models/1992-jaguar-xj220-7dd7bc17b4564f6eb03542ad6cab6dda), [2011 Lexus LFA](https://sketchfab.com/3d-models/2011-lexus-lfa-83d062d1cd144e6a944c7415ef864889), [2013 Subaru BRZ](https://sketchfab.com/3d-models/2013-subaru-brz-9619c092b4dd496a978dee79194da288), [2018 Subaru WRX STI](https://sketchfab.com/3d-models/2018-subaru-wrx-sti-96a423cba0ff4a7f82aee9d885abb9af), [2008 Mazda Furai Concept](https://sketchfab.com/3d-models/2008-mazda-furai-concept-65bf42f507724b418104b487b10f84e2), [2021 Jeep Grand Commander (K8)](https://sketchfab.com/3d-models/2021-jeep-grand-commander-k8-10ce4861ef62411183c185ca1998d1c2), [2020 Jeep Gladiator](https://sketchfab.com/3d-models/2020-jeep-gladiator-98bc399af1e948eda5db6d75c5bb649d), [2025 Rimac Nevera R](https://sketchfab.com/3d-models/2025-rimac-nevera-r-755944b48f4b49bd820fa7cb73d906c5), [2011 Mercedes-Benz Silver Lightning Concept](https://sketchfab.com/3d-models/2011-mercedes-benz-silver-lightning-concept-ce756f30cc4541f28f641f6d34bdb2d7), [2004 Mercedes-Benz SLR McLaren](https://sketchfab.com/3d-models/2004-mercedes-benz-slr-mclaren-6dd3f12d311d4d1f8a55ce0e1596a442), [1995 McLaren F1 LM](https://sketchfab.com/3d-models/1995-mclaren-f1-lm-a0ef25e23a4a423d8fca5c62da54db77), [2018 McLaren X2](https://sketchfab.com/3d-models/2018-mclaren-x2-eae68a4f0dbd479d9607908c920243ce) by Ddiaz Design, licensed CC Attribution-NonCommercial-ShareAlike 4.0. Changed: converted and simplified, live gauges and mirrors added.
- The NonCommercial-ShareAlike models may not be used in a paid or ad-supported release, and versions of them must be shared under the same licence.
- 2021 RAM 1500 TRX and 2024 Ford F-150 Raptor R: add the author and licence from each model's Sketchfab page.

## Driver settings

Press **F2** while driving or select **Driver settings** in the pause menu. Keyboard and controller assignments save in this browser. Select a binding and press a key, press a gamepad button, or move a stick. Assigning an occupied input swaps the two actions. Delete clears a binding and Esc cancels capture. Reset tab restores the defaults on the current tab.

| Action | Keyboard | Standard controller |
| --- | --- | --- |
| Accelerate / brake | W / S | RT / LT |
| Steer | A / D | Left stick |
| Look around / back | Comma / period / B | Right stick, pull down for rear view |
| Handbrake | Tap Space | A |
| 360 drift | Hold Space for 0.32 seconds while moving forward above 22 mph. Use A or D to choose the direction. Release before the next spin. | — |
| Shift down / up in manual | Z / X | LB / RB |
| Traction control / ABS | T / Y | Assign in Controller |
| Speed limiter | U | Assign in Controller |
| Horn | Hold J | Hold B |
| Left / right indicators | Q / E | D-pad left / right |
| Hazards | Slash, or the triangle button at the top right | D-pad down |
| Auto / off / dipped / high | L | D-pad up |
| Switch high and dipped | K | Assign in Controller |
| Flash headlights | Hold left Shift | Hold R3 |
| Radio | O | View / Share |
| Previous built-in track / next song | I / N | Assign in Controller |
| Camera / cruise / repair | C / V / R | Y / L3 / X |
| Pause | Esc | Menu / Options |

Driving includes traction intervention, ABS, a throttle limiter in km/h, horn volume, indicator speed, auto-cancel, indicator sound and a status overlay. The limiter cuts engine power and does not brake downhill. Feedback includes a rumble test, vibration intensity, stick dead zone, response curve, steering sensitivity and camera sensitivity. Rumble requires a controller and browser with dual-rumble support.

### Traffic assets

On autopilot, time slows before each junction and a prompt offers both roads with straight on already picked. Choose with left and right, lock early with Enter, or wait for 3-2-1. The logic is in `assets/road-choice.js`.

Run `node --test` to check the simulation, controls and meshes. All tests live in `tests/`; run them from the project root. The lightweight meshes are checked in. To regenerate the eight simplified garage variants from the full models, install meshoptimizer 1.3.0 as a build tool and run `node tools/rebuild-traffic.mjs`. Run `python tools/build-svj.py <svj.glb> <svj.zip>` for both Aventador variants after any legacy conversions. The other three traffic vehicles remain in the original compressed bundle.
