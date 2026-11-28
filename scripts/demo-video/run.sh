#!/usr/bin/env bash
# Re-records the side-by-side demo video in one command (see README.md). CC BY-SA 4.0.
#   API_URL (default http://localhost:8109) and WEB_URL (default http://localhost:3109) must be running with
#   MOCK_MODE=true and DEMO_TODAY=2026-11-27. The demo on API_URL is RESET: never point this at a stage demo.
#   SIM_UDID: an existing simulator to use; otherwise a fresh iPhone 18 Pro is created and deleted afterwards.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
export API_URL="${API_URL:-http://localhost:8109}"
export WEB_URL="${WEB_URL:-http://localhost:3109}"
DERIVED="$HERE/.derived"

command -v ffmpeg >/dev/null || brew install ffmpeg
command -v rsvg-convert >/dev/null || brew install librsvg
command -v xcodegen >/dev/null || brew install xcodegen
curl -fsS "$API_URL/health" >/dev/null || { echo "API not reachable at $API_URL"; exit 1; }
curl -fsS -o /dev/null "$WEB_URL" || { echo "Web not reachable at $WEB_URL"; exit 1; }
curl -fsS "$API_URL/bank/status" | grep -q '"mock_mode":true' || { echo "The API must run with MOCK_MODE=true"; exit 1; }

CREATED=""
if [[ -z "${SIM_UDID:-}" ]]; then
  RUNTIME="$(xcrun simctl list runtimes -j | python3 -c 'import json,sys; r=[x for x in json.load(sys.stdin)["runtimes"] if x["platform"]=="iOS" and x["isAvailable"]]; print(r[-1]["identifier"])')"
  SIM_UDID="$(xcrun simctl create "Pyxis Demo Video" com.apple.CoreSimulator.SimDeviceType.iPhone-18-Pro "$RUNTIME")"
  CREATED="$SIM_UDID"
  echo "Created simulator $SIM_UDID ($RUNTIME)"
fi
cleanup() { if [[ -n "$CREATED" && -z "${KEEP_SIM:-}" ]]; then xcrun simctl shutdown "$CREATED" || true; xcrun simctl delete "$CREATED" || true; fi; }
trap cleanup EXIT
export SIM_UDID

xcrun simctl bootstatus "$SIM_UDID" -b >/dev/null
xcrun simctl status_bar "$SIM_UDID" override --time 9:41 --dataNetwork wifi --wifiMode active --wifiBars 3 \
  --cellularMode active --cellularBars 4 --batteryState charged --batteryLevel 100

(cd "$ROOT/ios" && xcodegen generate >/dev/null)
xcodebuild -project "$ROOT/ios/Pyxis.xcodeproj" -scheme Pyxis -destination "id=$SIM_UDID" \
  -derivedDataPath "$DERIVED" build-for-testing -quiet
XCTESTRUN="$(ls "$DERIVED"/Build/Products/*.xctestrun | head -1)"
export XCTESTRUN

node "$HERE/record.mjs"
node "$HERE/compose.mjs"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,pix_fmt,r_frame_rate \
  "$ROOT/docs/demo/pyxis-demo.mp4"
