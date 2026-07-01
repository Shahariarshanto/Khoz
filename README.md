# Mi 11i Research Bot — Setup Guide

A zero-cost Telegram research agent. Runs on your Mi 11i, controlled from your
Nord 5. Searches 4-5 distinct websites per question and answers in an
analytical, scannable style.

## 1. Get your free API keys (no card needed anywhere)

- **Telegram bot token**: Message `@BotFather` on Telegram → `/newbot` →
  follow prompts → copy the token it gives you.
- **Gemini API key (primary)**: Sign up free at https://aistudio.google.com
  → Get API Key. No card required. This is the main brain — most generous
  free tier (1,500 requests/day, very high tokens/minute).
- **Groq API key (fallback 1)**: Sign up free at https://console.groq.com →
  API Keys → Create key. Fast, no card required.
- **OpenRouter API key (fallback 2)**: Sign up free at https://openrouter.ai
  → Keys → Create key. No card required. Last-resort fallback (50
  requests/day on the unfunded free tier).

The bot tries Gemini first on every call, falls back to Groq if Gemini is
rate-limited or down, then OpenRouter as a last resort. If all three are
exhausted on a given day, the bot tells you plainly instead of crashing.

## 2. Set up Termux on the Mi 11i

Install **Termux** and **Termux:Boot** from F-Droid (not Play Store — the
Play Store version is outdated and broken). https://f-droid.org

```bash
pkg update && pkg upgrade -y
pkg install python git -y
termux-setup-storage
```

## 3. Get the bot files onto the phone

Easiest path: push this `mi11i_bot` folder to a private GitHub repo, then on
the phone:

```bash
git clone https://github.com/yourusername/mi11i_bot.git
cd mi11i_bot
pip install -r requirements.txt
cp .env.example .env
nano .env   # paste in your TELEGRAM_BOT_TOKEN and GROQ_API_KEY, save with Ctrl+O, exit Ctrl+X
chmod +x run_bot.sh
```

## 4. Test it

```bash
python bot.py
```

Open Telegram, find your bot, send `/start`, then ask it a real question
("what's the latest on X"). It should search, scrape, and reply with an
answer plus a source list at the bottom. Ctrl+C to stop once confirmed
working.

## 5. Make it survive phone restarts and stay alive 24/7

**Prevent Android from killing Termux:**
- Open Termux → long-press the notification → "Don't kill app" / disable
  battery optimization for Termux in Android settings (Settings → Apps →
  Termux → Battery → Unrestricted).
- Run once per session (or add to `.bashrc`):
  ```bash
  termux-wake-lock
  ```
  This stops the CPU from sleeping while Termux is open.

**Auto-start on phone boot (via Termux:Boot):**
```bash
mkdir -p ~/.termux/boot
cat > ~/.termux/boot/start_bot.sh << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
cd ~/mi11i_bot
bash run_bot.sh
EOF
chmod +x ~/.termux/boot/start_bot.sh
```
Now the bot auto-launches whenever the phone reboots.

**Keep it running long-term:** the simplest reliable method is leaving the
phone on a charger, screen off, with Termux running in the background and
battery optimization disabled for it. The `run_bot.sh` watchdog restarts the
Python process automatically if it ever crashes — you don't need to babysit
it.

## 6. Daily use

From your Nord 5, just message the bot on Telegram normally. Use `/clear` to
wipe its memory of the current chat if you want to start a fresh topic.

## Notes on cost and limits

- Everything here is free: Groq's API free tier, DuckDuckGo search (no key
  required), and `trafilatura` for scraping all have no cost.
- Groq's free tier has rate limits (requests/minute and tokens/day). For
  personal use this is normally not an issue. If you hit limits often, you
  can wire in OpenRouter's free Llama 3.3 model as a fallback — ask Claude
  to add that if needed, the config.py already has a placeholder for it.
- The bot deliberately avoids inline citations mid-answer and instead lists
  sources at the end, per your preference.
