#!/usr/bin/env bash
set -e

cd "$(dirname "${BASH_SOURCE[0]}")"

python -m pip install -r requirements.txt
python seed.py

URL="http://127.0.0.1:5000/"
flask --app app --debug run --host 127.0.0.1 --no-reload &
SERVER_PID=$!

cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Waiting for WALRDLO at $URL ..."
until curl -fsS "$URL" >/dev/null 2>&1; do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    wait "$SERVER_PID"
    exit $?
  fi
  sleep 1
done

if command -v cmd.exe >/dev/null 2>&1; then
  cmd.exe /c start "" "$URL" >/dev/null 2>&1 || true
elif command -v wslview >/dev/null 2>&1; then
  wslview "$URL" >/dev/null 2>&1 || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" >/dev/null 2>&1 &
elif command -v open >/dev/null 2>&1; then
  open "$URL" >/dev/null 2>&1 &
else
  echo "Open this URL in your browser: $URL"
fi

echo "WALRDLO is running. Press Ctrl+C to stop it."
wait "$SERVER_PID"