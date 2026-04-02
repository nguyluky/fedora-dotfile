#!/usr/bin/env bash
# Terminate already running bar instances
killall -q polybar

# Wait until the processes have been shut down
while pgrep -u $UID -x polybar >/dev/null; do sleep 1; done

# ... then proceed with your xrandr loop

if command -v xrandr >/dev/null 2>&1; then
  xrandr --query | grep " connected" | cut -d" " -f1 | while read -r m; do
    MONITOR="$m" polybar --reload example &
  done
else
  polybar --reload example &
fi
