#!/bin/sh
# YourPersonalInformation concept preview for macOS.
# Double-click this file in Finder, or run ./preview.command in Terminal.
cd "$(dirname "$0")" || exit 1

pause() {
  printf '\nPress Return to close this window...'
  read -r _
}

if ! command -v python3 >/dev/null 2>&1 ||
  ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  echo
  echo "Python 3 was not found."
  echo "Install it from https://www.python.org/downloads/"
  echo "or run: xcode-select --install"
  echo
  echo "You can still open index.html directly in a browser."
  pause
  exit 1
fi

echo
echo "  YourPersonalInformation concept preview"
echo "  http://127.0.0.1:4173"
echo
echo "  Leave this window open while you browse."
echo "  Press Control-C to stop the preview."
echo

# Open the browser once the local server is actually responding.
(
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    if curl -fsS "http://127.0.0.1:4173/index.html" >/dev/null 2>&1; then
      open "http://127.0.0.1:4173/index.html"
      exit 0
    fi
    sleep 1
  done
  open "http://127.0.0.1:4173/index.html"
) &
python3 -m http.server 4173 --bind 127.0.0.1
