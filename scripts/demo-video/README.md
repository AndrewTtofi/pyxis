# Demo video: web and iPhone side by side

Builds `docs/demo/pyxis-demo.mp4` (copied to `web/public/pitch/demo.mp4`, poster `web/public/pitch/demo-poster.jpg`):
Maria's bakery on the web app (left) and the iPhone app (right), driven from one timeline against **one** demo
API, so what Maria does on one screen shows up on the other. 1920×1080, H.264 yuv420p, 30 fps, no audio,
faststart, about 77 seconds (it fits the 85-second demo slot with the switch to and from the video). Licence: CC BY-SA 4.0.

| Step | Web | iPhone | Caption |
| --- | --- | --- | --- |
| 1 | Home: "fine until 11 February" | Home: the same briefing | Maria's bakery, on the web and on her iPhone… |
| 2 | **See your cash flow**: €4,607 short on 12 Feb, the red dip | scrolls to the forecast chart | Pyxis sees February in November… |
| 3 | **Approve all** → €668 | pull to refresh → €668, the bridge offer | One tap approves Pyxis's plan… |
| 4 | **Apply in one tap** (€1,000 bridge) → stays above zero | pull to refresh → fine, "Now grow" | Bank of Cyprus covers the rest… |
| 5 | Now grow: +€19,087, 9 months | **Apply for the growth package** → confirm | Now grow… / Maria applies on her iPhone… |
| (6) | Everyone wins | only with `WITH_GREEK=1` (about 15 s more): relaunches in Greek (cut), Ask Pyxis "Πώς μπορώ να αναπτυχθώ;" | She asks in Greek… |
| end | | | "Maria found out in November, not February." |

The exact timestamps of the last render are in `out/video-timeline.json`.

## Re-record in one command

```bash
# 1. A private demo stack (NOT the stage one: the script resets the demo). Postgres with an empty database, then:
cd api && DATABASE_URL=postgresql+psycopg://app:app@localhost:5432/app_video .venv/bin/alembic upgrade head
DATABASE_URL=postgresql+psycopg://app:app@localhost:5432/app_video MOCK_MODE=true DEMO_TODAY=2026-11-27 \
  CORS_ORIGINS=http://localhost:3109 BOC_REDIRECT_URI=http://localhost:3109/callback/boc PUBLIC_WEB_URL=http://localhost:3109 \
  .venv/bin/uvicorn app.main:app --port 8109 &
cd ../web && NEXT_PUBLIC_API_URL=http://localhost:8109 pnpm build && pnpm start -p 3109 &

# 2. Record and compose (creates its own iPhone 18 Pro simulator and deletes it afterwards)
scripts/demo-video/run.sh
```

Options (environment): `API_URL` (default `http://localhost:8109`), `WEB_URL` (`http://localhost:3109`), `SIM_UDID`
(use an existing simulator), `KEEP_SIM=1`, `WITH_GREEK=1` (adds the Greek question), `CTRL_PORT` (`8119`). Needs Xcode, Node, ffmpeg, rsvg-convert and
xcodegen (`run.sh` installs the last three with Homebrew if missing). A run takes about 4 minutes.

## How it works

- `record.mjs`: resets the demo and connects Bank of Cyprus on the web, starts the XCUITest, then records the
  web page (CDP screencast, 1440×900 JPEG frames with timestamps) and the simulator (`simctl io recordVideo`).
  It plays the story with a visible cursor and marks where each segment starts and ends (wall clock).
  The iOS test (`ios/PyxisUITests/DemoVideoUITests.swift`, skipped unless `PYXIS_RECORD=1`) polls
  `GET :8119/step` and reports `GET :8119/ev?name=…` (with the tap position, for the tap markers). Writes
  `out/timeline.json`, `out/phone.mp4`, `out/web-frames/`.
- `compose.mjs`: turns both recordings into constant 30 fps, renders the overlays (ink background with the
  browser and phone frames, the caption bar with step dots, labels, wordmark) with Playwright, cuts one clip per
  segment at the same wall-clock window from both recordings (the iPhone's Greek relaunch falls between two
  segments, so it's cut), adds the closing card and encodes the final file and the poster.
- `captions.mjs`: the caption of each segment and the closing line. Change a caption there and run
  `node scripts/demo-video/compose.mjs` to re-render without re-recording.

Nothing it makes is committed: the raw recordings stay in `out/`, and the final video and poster are git-ignored
local files (`docs/demo/*.mp4`, `web/public/pitch/demo.mp4`, `web/public/pitch/demo-poster.jpg`). Copy them to the
stage laptop, or re-record there.
