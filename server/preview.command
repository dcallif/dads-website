#!/bin/sh
# YourPersonalInformation Django build preview for macOS.
# Double-click this file in Finder, or run ./preview.command in Terminal.
cd "$(dirname "$0")" || exit 1

pause() {
  printf '\nPress Return to close this window...'
  read -r _
}

python_missing() {
  echo
  echo "Python 3.12 or newer was not found."
  echo "Install it from https://www.python.org/downloads/ and try again."
  pause
  exit 1
}

install_failed() {
  echo
  echo "Installing requirements failed. Check the messages above."
  pause
  exit 1
}

failed() {
  echo
  echo "Could not prepare the database. Check the messages above."
  pause
  exit 1
}

# macOS has no bare "python" command. Look for a 3.12+ interpreter under the
# names macOS, Homebrew, and the python.org installer provide.
PYTHON=""
for candidate in python3.13 python3.12 python3; do
  if command -v "$candidate" >/dev/null 2>&1 &&
    "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done

[ -n "$PYTHON" ] || python_missing

VENV_PYTHON=".venv/bin/python"

# A folder copied from Windows can contain a Windows-only .venv. Rebuild it
# with the Mac interpreter instead of failing on the missing bin/python.
if [ -d .venv ] && [ ! -x "$VENV_PYTHON" ]; then
  echo "Replacing the incompatible virtual environment..."
  rm -rf .venv
fi

if [ ! -x "$VENV_PYTHON" ]; then
  echo "Creating the Python environment..."
  "$PYTHON" -m venv .venv || python_missing
  "$VENV_PYTHON" -m pip install --quiet --upgrade pip
  "$VENV_PYTHON" -m pip install --quiet -r requirements.txt || install_failed
fi

"$VENV_PYTHON" manage.py migrate --noinput || failed

echo
echo "  YourPersonalInformation - Django build"
echo "  http://127.0.0.1:8000"
echo
echo "  Register at http://127.0.0.1:8000/register/"
echo "  Press Control-C to stop."
echo

# Open the browser only once Django is accepting requests. The first run can
# spend a few seconds applying migrations before the port is ready.
(
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    if curl -fsS "http://127.0.0.1:8000/healthz" >/dev/null 2>&1; then
      open "http://127.0.0.1:8000/"
      exit 0
    fi
    sleep 1
  done
  open "http://127.0.0.1:8000/"
) &
"$VENV_PYTHON" manage.py runserver 127.0.0.1:8000
