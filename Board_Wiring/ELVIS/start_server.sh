#!/bin/bash
# One-click start for the Door Alarm build guide.
# Serves the page on your Wi-Fi (Mac -> iPhone / iPad) and opens it in your browser.
# Stop: press Ctrl-C or close this window.   Usage: ./start_server.sh [port]
DIR="$(cd "$(dirname "$0")" && pwd)"; cd "$DIR" || exit 1
PAGE="Door_Alarm_ELVIS_3D.html"
PORT="${1:-8000}"
command -v python3 >/dev/null || { echo "python3 not found. Install it from python.org, then try again."; read -r -p "Press Return to close."; exit 1; }
[ -f "$PAGE" ] || { echo "Cannot find $PAGE in $DIR"; read -r -p "Press Return to close."; exit 1; }
# Already running? Just open it.  Port taken by something else? Use the next free one.
for i in $(seq 0 20); do
  P=$((PORT+i))
  if lsof -nP -iTCP:"$P" -sTCP:LISTEN >/dev/null 2>&1; then
    if [ "$(curl -s -o /dev/null -m 2 -w '%{http_code}' "http://localhost:$P/$PAGE")" = "200" ]; then
      echo "The guide is already running on port $P."; [ -z "$NO_OPEN" ] && open "http://localhost:$P/$PAGE"; exit 0
    fi
    continue
  fi
  PORT=$P; break
done
[ -z "$NO_OPEN" ] && ( sleep 1.2; open "http://localhost:$PORT/$PAGE" ) &
exec python3 serve_for_ipad.py "$PORT"
