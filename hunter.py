import json
import random
import time

import requests
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DISCORD_WEBHOOK_URL = (
    "Your Discord Webhook URL"
)

SEARCH_URL = (
    "https://x.com/search?q=(%22hiring%22%20OR%20%22open%20roles%22%20OR%20%22job%20drop%22"
    "%20OR%20%22role%20remote%22)%20(%22backend%22%20OR%20%22full%20stack%22%20OR%20%22fullstack%22"
    "%20OR%20%22python%22)%20-filter%3Alinks%20-%22applied%22%20-%22unfair%22%20-%22flight%22"
    "%20-%22debate%22&f=live"
)

# Substrings that indicate noise, complaints, or off-topic discourse.
# Any tweet whose text contains one of these (case-insensitive) is skipped.
NOISE_PHRASES: list[str] = [
    "sat next to",
    "unfair treatment",
    "applied for",
    "who would you bet on",
]

# Path to your exported cookie file.  Export cookies from a logged-in browser
# session (e.g. with a "Cookie-Editor" extension) and save them as JSON.
COOKIES_FILE = "x_cookies.json"

# Base polling interval (seconds). A random jitter of 30-180 s is added on
# top of this so requests never arrive on a predictable schedule.
BASE_INTERVAL = 900

SEEN_POSTS: set[str] = set()

# ---------------------------------------------------------------------------
# Stealth: initialization script injected into every new page context.
# Removes the navigator.webdriver flag and fakes a convincing browser profile.
# ---------------------------------------------------------------------------
STEALTH_INIT_SCRIPT = """
// --- Remove webdriver flag ---
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined,
});

// --- Fake realistic plugin list ---
Object.defineProperty(navigator, 'plugins', {
    get: () => [
        { name: 'Chrome PDF Plugin',      filename: 'internal-pdf-viewer' },
        { name: 'Chrome PDF Viewer',      filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai' },
        { name: 'Native Client',          filename: 'internal-nacl-plugin' },
    ],
});

// --- Fake language list ---
Object.defineProperty(navigator, 'languages', {
    get: () => ['en-US', 'en'],
});

// --- Conceal Permissions API fingerprint ---
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (parameters) =>
    parameters.name === 'notifications'
        ? Promise.resolve({ state: Notification.permission })
        : originalQuery(parameters);
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_cookies(path: str) -> list[dict]:
    """Reads cookies from a JSON file produced by a browser export tool."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        print(f"[WARN] Cookie file '{path}' not found. Proceeding without auth cookies.")
        return []
    except json.JSONDecodeError as exc:
        print(f"[ERROR] Could not parse '{path}': {exc}")
        return []


def send_to_discord(username: str, text: str, post_url: str) -> None:
    """Sends a formatted notification card to the configured Discord channel."""
    payload = {
        "embeds": [
            {
                "title": f"🚨 New Lead from @{username}",
                "description": text,
                "url": post_url,
                "color": 5814783,
                "fields": [
                    {
                        "name": "Action",
                        "value": f"[Click here to reply immediately]({post_url})",
                    }
                ],
            }
        ]
    }

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        if response.status_code == 204:
            print(f"[LOG] Successfully alerted for post by @{username}")
        else:
            print(f"[ERROR] Discord returned status {response.status_code}: {response.text[:200]}")
    except Exception as exc:
        print(f"[ERROR] Failed to send to Discord: {exc}")


# ---------------------------------------------------------------------------
# Core scraping function
# ---------------------------------------------------------------------------

def check_new_leads() -> None:
    """Spawns a stealth browser instance, reads the live feed, and extracts leads."""
    print("[LOG] Scanning X for new leads...")

    cookies = load_cookies(COOKIES_FILE)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                # Disable the flag that exposes automation
                "--disable-blink-features=AutomationControlled",
                # Suppress infobars / extension warnings that real browsers hide
                "--disable-infobars",
                "--no-sandbox",
                "--disable-setuid-sandbox",
            ],
        )

        context = browser.new_context(
            # ---- Identity / fingerprint ----------------------------------------
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            # ---- Viewport: standard 1080p desktop resolution -------------------
            viewport={"width": 1920, "height": 1080},
            # ---- Locale / timezone look like organic traffic -------------------
            locale="en-US",
            timezone_id="America/New_York",
            # ---- Extra HTTP headers that real Chrome sends ---------------------
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "sec-ch-ua": '"Chromium";v="125", "Google Chrome";v="125", "Not-A.Brand";v="99"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
            },
        )

        # ---- Inject stealth script before any page JS runs --------------------
        context.add_init_script(STEALTH_INIT_SCRIPT)

        # ---- Load cookies from file instead of storage_state.json -------------
        if cookies:
            # Playwright requires the 'domain' key; some exporters use 'domain',
            # others use 'url'. Normalise as needed.
            normalised = []
            for c in cookies:
                entry: dict = {
                    "name":  c.get("name", ""),
                    "value": c.get("value", ""),
                }
                # Support both 'domain' and bare 'url' from different exporters
                if "domain" in c:
                    entry["domain"] = c["domain"]
                if "path" in c:
                    entry["path"] = c["path"]
                if "secure" in c:
                    entry["secure"] = c["secure"]
                if "httpOnly" in c:
                    entry["httpOnly"] = c["httpOnly"]
                if "sameSite" in c:
                    entry["sameSite"] = c["sameSite"]
                if "expires" in c:
                    entry["expires"] = c["expires"]
                normalised.append(entry)
            try:
                context.add_cookies(normalised)
                print(f"[LOG] Loaded {len(normalised)} cookies from '{COOKIES_FILE}'.")
            except Exception as exc:
                print(f"[WARN] Could not inject cookies: {exc}")

        page = context.new_page()

        try:
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60_000)

            # ---- Graceful wait with explicit timeout handling -----------------
            try:
                page.wait_for_selector(
                    'article[data-testid="tweet"]',
                    timeout=20_000,
                )
            except PlaywrightTimeoutError:
                print("[LOG] Tweet articles did not appear within 20 s — X may be gating the page.")
                return

            tweets = page.query_selector_all('article[data-testid="tweet"]')
            print(f"[LOG] Found {len(tweets)} tweet(s) on page.")

            for tweet in tweets:
                # ---- Extract unique tweet URL --------------------------------
                link_element = tweet.query_selector('a[href*="/status/"]')
                if not link_element:
                    continue

                relative_path = link_element.get_attribute("href")
                parts = relative_path.split("/")
                if len(parts) < 2:
                    continue

                username = parts[1]
                post_url = f"https://x.com{relative_path}"

                if post_url in SEEN_POSTS:
                    continue

                # ---- Extract tweet text -------------------------------------
                text_element = tweet.query_selector('div[data-testid="tweetText"]')
                tweet_text = text_element.inner_text() if text_element else "[No text found]"

                # ---- Noise filter: skip conversational / off-topic tweets ----
                lower_text = tweet_text.lower()
                if any(phrase in lower_text for phrase in NOISE_PHRASES):
                    print(f"[FILTER] Skipped noisy tweet by @{username}")
                    continue

                SEEN_POSTS.add(post_url)
                send_to_discord(username, tweet_text, post_url)

        except PlaywrightTimeoutError as exc:
            # Catch timeouts from page.goto or any other timed operation
            print(f"[LOG] Navigation timed out: {exc}")
        except Exception as exc:
            print(f"[LOG] Unexpected error during scrape: {exc}")
        finally:
            browser.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("[LOG] Job Hunter Engine Started.")
    check_new_leads()

    while True:
        # Randomised jitter: base 15-min interval + 30-180 s of random delay.
        # This breaks the predictable timing pattern that anti-bot systems detect.
        jitter = random.randint(30, 180)
        sleep_duration = BASE_INTERVAL + jitter
        print(f"[LOG] Sleeping for {sleep_duration}s before next scan ({BASE_INTERVAL}s base + {jitter}s jitter).")

        try:
            time.sleep(sleep_duration)
        except KeyboardInterrupt:
            print("\n[LOG] Script stopped by user.")
            break

        try:
            check_new_leads()
        except KeyboardInterrupt:
            print("\n[LOG] Script stopped by user.")
            break
        except Exception as exc:
            print(f"[CRITICAL ERROR] Main loop encountered an issue: {exc}")