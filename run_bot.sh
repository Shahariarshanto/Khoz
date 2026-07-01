#!/data/data/com.termux/files/usr/bin/bash
# run_bot.sh — keeps the bot alive forever, restarting on crash.
cd "$(dirname "$0")"
while true; do
    echo "[$(date)] Starting bot..."
    python bot.py
    echo "[$(date)] Bot exited/crashed. Restarting in 5s..."
    sleep 5
done
