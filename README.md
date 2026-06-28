# 🤖 X Job Hunter Bot

> A headless Playwright automation engine that monitors X (Twitter) live search 24/7 and fires real-time Discord alerts the moment a high-intent developer hiring post appears — before anyone else sees it.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Playwright](https://img.shields.io/badge/Playwright-1.60-green?style=flat-square&logo=playwright)
![Platform](https://img.shields.io/badge/Platform-Ubuntu%2024.04-orange?style=flat-square&logo=ubuntu)
![License](https://img.shields.io/badge/License-MIT-lightgrey?style=flat-square)

---

## ✨ What It Does

Most job hunters refresh X manually, miss the post by hours, and reply too late. This bot eliminates that gap entirely.

It runs silently in the background, polls X's live search feed every ~15 minutes with a randomised jitter interval, deduplicates results, filters out noise, and immediately sends a rich Discord embed for every new hiring post it finds — so you can reply within minutes of the post going live.

---

## 🚀 Features

| Feature | Detail |
|---|---|
| **Stealth anti-detection** | Removes `navigator.webdriver`, injects realistic plugin/language fingerprints, sets 1920×1080 viewport, spoofs locale & timezone headers |
| **Cookie-based auth** | Loads a live X session from `x_cookies.json` via `context.add_cookies()` — no brittle `storage_state.json` |
| **High-intent query** | Multi-term search targeting `hiring`, `open roles`, `job drop`, `backend`, `fullstack`, `python` with X-side `-filter` exclusions |
| **Python noise filter** | Skips tweets containing conversational phrases (`"applied for"`, `"unfair treatment"`, etc.) before they ever reach Discord |
| **Randomised jitter** | Sleep interval = 900s base + random 30–180s jitter — breaks predictable timing patterns that anti-bot systems flag |
| **Deduplication cache** | In-memory `SEEN_POSTS` set ensures you never get alerted for the same post twice per session |
| **Graceful error handling** | Timeout-specific `PlaywrightTimeoutError` handling keeps the infinite loop alive through transient failures |
| **Discord rich embeds** | Alerts include author, tweet text, direct reply URL, and colour-coded embed card |

---

## 📋 Prerequisites

- Python 3.10+
- A **burner X account** (recommended — do not use your main account)
- A Discord server with an incoming webhook configured
- Ubuntu 24.04 (or any modern Linux distro)

---

## ⚙️ Setup

### 1. Clone the repo

```bash
git clone https://github.com/kumardigamberjha/X_job_hunter_bot.git
cd X_job_hunter_bot
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install playwright requests
playwright install chromium
```

### 3. Export your X session cookies

1. Log into your burner X account in **Chrome or Firefox**
2. Install the [Cookie-Editor](https://cookie-editor.com/) browser extension
3. Click the extension → **Export → JSON**
4. Save the file as `x_cookies.json` in the project root

> See `x_cookies_example.json` for the expected schema.

### 4. Set your Discord webhook URL

Open `hunter.py` and replace the placeholder:

```python
DISCORD_WEBHOOK_URL = "Your Discord Webhook URL"
```

with your actual webhook URL from **Discord → Server Settings → Integrations → Webhooks**.

### 5. Run the bot

```bash
python hunter.py
```

**Expected output:**

```
[LOG] Job Hunter Engine Started.
[LOG] Scanning X for new leads...
[LOG] Loaded 10 cookies from 'x_cookies.json'.
[LOG] Found 12 tweet(s) on page.
[LOG] Successfully alerted for post by @hotfixjobs
[LOG] Sleeping for 943s before next scan (900s base + 43s jitter).
```

---

## 🔍 How the Search Query Works

The bot targets X's live feed using a layered query:

```
("hiring" OR "open roles" OR "job drop" OR "role remote")
("backend" OR "full stack" OR "fullstack" OR "python")
-filter:links -"applied" -"unfair" -"flight" -"debate"
```

**X-side exclusions** block complaint threads, debate posts, and unrelated rants at the query level. The **Python noise filter** then catches anything that slips through:

```python
NOISE_PHRASES = [
    "sat next to",
    "unfair treatment",
    "applied for",
    "who would you bet on",
]
```

Add more phrases to this list any time — no other code changes needed.

---

## 📁 Project Structure

```
X_job_hunter_bot/
├── hunter.py               # Main bot engine
├── x_cookies_example.json  # Cookie schema template (safe to commit)
├── x_cookies.json          # Your live session cookies (gitignored)
├── .gitignore
└── README.md
```

---

## 🔒 Security Notes

- **`x_cookies.json` is gitignored** — your session credentials will never be committed
- **Never use your primary X account** — use a dedicated burner account
- X sessions expire after a few days of inactivity. Re-export cookies from the browser when the bot stops finding results
- Store your Discord webhook URL as an environment variable in production rather than hardcoding it

---

## 🛠️ Customisation

| What to change | Where |
|---|---|
| Search keywords / niche | `SEARCH_URL` in `hunter.py` |
| Noise filter phrases | `NOISE_PHRASES` list in `hunter.py` |
| Poll interval | `BASE_INTERVAL` (seconds) in `hunter.py` |
| Jitter range | `random.randint(30, 180)` in the main loop |
| Discord embed appearance | `send_to_discord()` function |

---

## 📜 License

MIT — use freely, fork openly, build boldly.

---

<p align="center">Built for developers who reply first.</p>
