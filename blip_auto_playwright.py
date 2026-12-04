#!/usr/bin/env python3
"""
Blip Cards Auto Script using Playwright
No anon key needed - real browser handles Supabase auth automatically
"""

import asyncio
import json
import random
import re
import string
import sys
import time
import argparse
import imaplib
import email
import hashlib
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("Playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)

# ============================================================
# CONFIGURATION
# ============================================================
API_BASE = "https://c--1c150028-eec8-4763-b460-4f3bf105925c-prod.lovable.cloud"
SESSION_URL = f"{API_BASE}/auth/v1/user"
MAILTICKING = "https://www.mailticking.com"
TEMPMAIL_PLUS = "https://tempmail.plus"
TMPLUS_DOMS = ["mailto.plus", "fexpost.com", "fexbox.org", "mailbox.in.ua"]

XPT_VERIFY = "https://blipcards.app/_serverFn"

UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

TIMEZONES = [
    "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
    "Europe/London", "Europe/Paris", "Europe/Berlin", "Europe/Rome",
    "Asia/Tokyo", "Asia/Shanghai", "Asia/Singapore", "Asia/Dubai",
    "America/Toronto", "America/Vancouver", "Australia/Sydney", "Australia/Melbourne",
]

LOCALES = [
    "en-US", "en-GB", "en-CA", "en-AU", "de-DE", "fr-FR", "es-ES", "it-IT",
    "pt-BR", "ja-JP", "ko-KR", "zh-CN", "zh-TW", "nl-NL", "pl-PL",
]

VIEWPORTS = [
    {"width": 1366, "height": 768},
    {"width": 1920, "height": 1080},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
    {"width": 1280, "height": 720},
    {"width": 1600, "height": 900},
    {"width": 1280, "height": 800},
    {"width": 1440, "height": 768},
]

STEALTH_SCRIPT = """
// Hide webdriver property
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });

// Hide chrome.runtime
window.chrome = { runtime: {} };

// Mock permissions
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (parameters) => (
    parameters.name === 'notifications' ?
    Promise.resolve({ state: Notification.permission }) :
    originalQuery(parameters)
);

// Mock plugins
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });

// Mock languages
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });

// WebGL vendor spoof
const getParameter = WebGLRenderingContext.prototype.getParameter;
WebGLRenderingContext.prototype.getParameter = function(parameter) {
    if (parameter === 37445) return 'Intel Inc.';
    if (parameter === 37446) return 'Intel Iris OpenGL Engine';
    return getParameter(parameter);
};

// Canvas noise
const toDataURL = HTMLCanvasElement.prototype.toDataURL;
HTMLCanvasElement.prototype.toDataURL = function(type) {
    if (type === 'image/png') {
        const ctx = this.getContext('2d');
        const imgData = ctx.getImageData(0, 0, this.width, this.height);
        for (let i = 0; i < imgData.data.length; i += 4) {
            imgData.data[i] += Math.random() * 2 - 1;
            imgData.data[i + 1] += Math.random() * 2 - 1;
            imgData.data[i + 2] += Math.random() * 2 - 1;
        }
        ctx.putImageData(imgData, 0, 0);
    }
    return toDataURL.apply(this, arguments);
};

// Battery API spoof
navigator.getBattery = () => Promise.resolve({
    charging: true,
    chargingTime: 0,
    dischargingTime: Infinity,
    level: 1
});
"""

# Gmail IMAP for verification codes
GMAIL_USER = ""
GMAIL_APP_PASS = ""

# Load Gmail credentials from mail_config.json
def load_mail_config():
    global GMAIL_USER, GMAIL_APP_PASS
    try:
        import os
        config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mail_config.json")
        if os.path.exists(config_path):
            with open(config_path) as f:
                config = json.load(f)
                globals()['GMAIL_USER'] = config.get("gmail", "")
                globals()['GMAIL_APP_PASS'] = config.get("app_pass", "")
    except Exception as e:
        pass  # log not defined yet, just pass

CODE_RE = re.compile(r"\b(\d{6})\b")
TAG_RE = re.compile(r"<[^>]+>")

# Code input field selectors
CODE_SELECTORS = [
    'input[type="text"][placeholder*="code" i]',
    'input[placeholder*="code" i]',
    'input[placeholder*="Code" i]',
    'input[name*="code" i]',
    'input[id*="code" i]',
    'input[placeholder*="verification" i]',
    'input[placeholder*="Verification" i]',
    'input[placeholder*="otp" i]',
    'input[placeholder*="OTP" i]',
    'input[placeholder*="pin" i]',
    'input[placeholder*="PIN" i]',
    'input[placeholder*="authenticate" i]',
    'input[placeholder*="confirm" i]',
    'input[name*="otp" i]',
    'input[id*="otp" i]',
    'input[name*="pin" i]',
    'input[id*="pin" i]',
    'input[autocomplete="one-time-code"]',
    'input[autocomplete="otp"]',
    'input[inputmode="numeric"]',
    'input[maxlength="6"]',
    'input[data-testid*="code" i]',
    'input[data-testid*="otp" i]',
]

# Send code button selectors
SEND_CODE_SELECTORS = [
    'button:has-text("Send code")',
    'button:has-text("Send Code")',
    'button:has-text("Get code")',
    'button:has-text("Get Code")',
    'button:has-text("Send verification")',
    'button:has-text("Send Verification")',
]

STATS = {"ok": 0, "fail": 0}
DELAY = 6.0
OUT_FILE = "accounts.txt"
JSONL_FILE = "accounts.jsonl"

# ============================================================
# GMAIL IMAP FOR VERIFICATION CODES
# ============================================================
class GmailIMAP:
    """Read verification codes from Gmail via IMAP"""
    
    def __init__(self, email_user, app_password):
        self.email_user = email_user
        self.app_password = app_password
        self.imap = None
    
    def connect(self):
        """Connect to Gmail IMAP"""
        try:
            self.imap = imaplib.IMAP4_SSL("imap.gmail.com", 993)
            self.imap.login(self.email_user, self.app_password)
            return True
        except Exception as e:
            log(f"IMAP connection failed: {e}", "ERROR")
            return False
    
    def disconnect(self):
        """Close IMAP connection"""
        if self.imap:
            try:
                self.imap.close()
                self.imap.logout()
            except:
                pass
    
    def wait_for_code(self, timeout=120, interval=5, since=None):
        """
        Wait for verification code from Blip Cards emails
        since: datetime - only check emails after this time
        """
        if not self.connect():
            return None
        
        try:
            start_time = time.time()
            end_time = start_time + timeout
            
            while time.time() < end_time:
                try:
                    # Search for unseen emails from Blip Cards
                    self.imap.select("INBOX", readonly=True)
                    
                    # Search for unread emails from blipcards
                    search_criteria = '(UNSEEN FROM "blipcards" OR FROM "blipcards.app" OR SUBJECT "verify" OR SUBJECT "verification" OR SUBJECT "code")'
                    typ, data = self.imap.search(None, search_criteria)
                    
                    if typ == "OK" and data[0]:
                        email_ids = data[0].split()
                        # Get the latest email
                        for email_id in reversed(email_ids[-5:]):
                            typ, msg_data = self.imap.fetch(email_id, "(RFC822)")
                            if typ != "OK":
                                continue
                            
                            raw_email = msg_data[0][1]
                            msg = email.message_from_bytes(raw_email)
                            
                            # Check email date
                            email_date = msg.get("Date")
                            if email_date:
                                try:
                                    email_dt = parsedate_to_datetime(email_date).replace(tzinfo=None)
                                    if since and email_dt < since:
                                        continue
                                except:
                                    pass
                            
                            # Extract code from email
                            code = self._extract_code_from_email(msg)
                            if code:
                                # Mark as read
                                self.imap.store(email_id, "+FLAGS", "\\Seen")
                                return code
                    
                    log(f"  Waiting for verification code... ({int(end_time - time.time())}s left)")
                    time.sleep(interval)
                    
                except Exception as e:
                    log(f"IMAP search error: {e}", "WARN")
                    time.sleep(interval)
            
            return None
        finally:
            self.disconnect()
    
    def _extract_code_from_email(self, msg):
        """Extract 6-digit code from email"""
        body = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() in ["text/plain", "text/html"]:
                    try:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body += payload.decode("utf-8", errors="ignore")
                    except:
                        pass
        else:
            try:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode("utf-8", errors="ignore")
            except:
                pass
        
        # Also check subject
        subject = msg.get("Subject", "")
        body = subject + " " + body
        
        # Find 6-digit code
        match = re.search(r"\b(\d{6})\b", body)
        if match:
            code = match.group(1)
            # Basic validation - not all same digits
            if len(set(code)) > 1:
                return code
        return None


# ============================================================
# ALTCHA SOLVER (Proof-of-Work CAPTCHA)
# ============================================================
class AltchaSolver:
    """Altcha helper with automated solving disabled."""
    @staticmethod
    def solve_challenge(challenge, algorithm, maxnumber, salt):
        """Automated CAPTCHA solving is disabled."""
        log("Automated Altcha solving is disabled; manual completion is required.", "ERROR")
        return None
    
    @staticmethod
    async def solve_from_page(page):
        """Wait for a visible CAPTCHA and manual completion only; never solve it programmatically."""
        selector = 'altcha-widget, .altcha-widget, [altcha], altcha, altcha-form, .altcha, [class*="altcha"]'
        log("Checking for a visible Altcha CAPTCHA...")
        try:
            widget = None
            diagnostics = []
            for frame_index, frame in enumerate(page.frames):
                try:
                    matches = frame.locator(selector)
                    count = await matches.count()
                    visible_count = 0
                    for index in range(count):
                        candidate = matches.nth(index)
                        try:
                            if await candidate.is_visible():
                                visible_count += 1
                                if widget is None:
                                    widget = candidate
                        except Exception:
                            continue
                    diagnostics.append(f"frame#{frame_index}: matches={count}, visible={visible_count}")
                    if widget is not None:
                        break
                except Exception as e:
                    diagnostics.append(f"frame#{frame_index}: inspection failed ({type(e).__name__})")

            if widget is None:
                log("No visible Altcha widget found; " + "; ".join(diagnostics), "ERROR")
                return False

            try:
                await widget.screenshot(path="/tmp/blip-altcha-widget.png")
                log("CAPTCHA widget screenshot saved for manual review.")
            except Exception as e:
                log(f"Could not capture CAPTCHA widget: {e}", "WARN")

            log("CAPTCHA detected. Solve it manually in the visible browser; the script will continue automatically.")
            log("Waiting for manual CAPTCHA verification; no automated solving is active.")
            while True:
                try:
                    state = (await widget.get_attribute('data-state') or '').lower()
                    class_attr = (await widget.get_attribute('class') or '').lower()
                    nonce = await widget.get_attribute('nonce')
                    solution = widget.locator('input[type="hidden"][name="altcha"], input[name="altcha"]').first
                    solution_value = None
                    if await solution.count() > 0:
                        solution_value = await solution.get_attribute('value')
                    if (
                        state in {'verified', 'completed'}
                        or 'verified' in class_attr
                        or 'completed' in class_attr
                        or bool(nonce and nonce.strip())
                        or bool(solution_value and solution_value.strip())
                    ):
                        log("Manual CAPTCHA completion verified; continuing this signup attempt.")
                        return True
                except Exception:
                    pass
                await asyncio.sleep(0.5)
        except Exception as e:
            log(f"Manual CAPTCHA handling failed; skipping this account: {e}", "ERROR")
            return False
# ============================================================
# UTILITIES
# ============================================================
def log(msg, level="INFO"):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {msg}", flush=True)

def rnd(n=10):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))

def extract_code(raw):
    raw = raw.strip()
    if "/r/" in raw:
        raw = raw.split("/r/", 1)[1]
    elif raw.startswith("http"):
        raw = raw.rstrip("/").split("/")[-1]
    raw = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    return raw if 4 <= len(raw) <= 20 else ""

def pick_code(blob):
    txt = TAG_RE.sub(" ", blob)
    cands = re.findall(r"\b(\d{6})\b", txt)
    if not cands:
        return None
    near = re.search(r"(?:code|otp|verification)[^0-9]{0,25}(\d{6})", txt, re.I)
    if near:
        return near.group(1)
    for c in cands:
        if len(set(c)) > 1:
            return c
    return cands[0]

# ============================================================
# ROBUST SELECTORS
# ============================================================
EMAIL_SELECTORS = [
    'input[type="email"]',
    'input[name="email"]',
    'input[placeholder*="email" i]',
    'input[placeholder*="Email" i]',
    'input[autocomplete="email"]',
    'input[id*="email" i]',
    'input[name*="email" i]',
]

PASSWORD_SELECTORS = [
    'input[type="password"]',
    'input[name="password"]',
    'input[placeholder*="password" i]',
    'input[placeholder*="Password" i]',
    'input[autocomplete="current-password"]',
    'input[id*="password" i]',
    'input[name*="password" i]',
]

JOIN_SELECTORS = [
    'button:has-text("Join whitelist")',
    'a:has-text("Join whitelist")',
    'button:has-text("Join")',
    'a:has-text("Join")',
    'button:has-text("Sign up")',
    'a:has-text("Sign up")',
    '[href*="whitelist"]',
    'button:has-text("Get started")',
    'a:has-text("Get started")',
]

SUBMIT_SELECTORS = [
    'button[type="submit"]',
    'button:has-text("Sign up")',
    'button:has-text("Join")',
    'button:has-text("Continue")',
    'button:has-text("Submit")',
    'input[type="submit"]',
]

# ============================================================
# UTILITIES
# ============================================================
def log(msg, level="INFO"):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {msg}", flush=True)

def rnd(n=10):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))

def extract_code(raw):
    raw = raw.strip()
    if "/r/" in raw:
        raw = raw.split("/r/", 1)[1]
    elif raw.startswith("http"):
        raw = raw.rstrip("/").split("/")[-1]
    raw = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    return raw if 4 <= len(raw) <= 20 else ""

def pick_code(blob):
    txt = TAG_RE.sub(" ", blob)
    cands = re.findall(r"\b(\d{6})\b", txt)
    if not cands:
        return None
    near = re.search(r"(?:code|otp|verification)[^0-9]{0,25}(\d{6})", txt, re.I)
    if near:
        return near.group(1)
    for c in cands:
        if len(set(c)) > 1:
            return c
    return cands[0]

async def wait_and_click(page, selectors, timeout=10000, description="element"):
    """Try multiple selectors to find and click an element"""
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if await element.is_visible(timeout=timeout):
                await element.click()
                log(f"Clicked {description}: {selector}", "DEBUG")
                return True
        except Exception as e:
            log(f"Selector failed {selector}: {e}", "DEBUG")
            continue
    return False

async def wait_and_fill(page, selectors, value, timeout=10000, description="field"):
    """Try multiple selectors to find and fill an input"""
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if await element.is_visible(timeout=timeout):
                await element.fill(value)
                log(f"Filled {description}: {selector}", "DEBUG")
                return True
        except Exception as e:
            log(f"Selector failed {selector}: {e}", "DEBUG")
            continue
    return False

async def wait_for_element(page, selectors, timeout=10000, description="element"):
    """Wait for any of the selectors to be visible"""
    for selector in selectors:
        try:
            element = page.locator(selector).first
            await element.wait_for(state="visible", timeout=timeout)
            log(f"Found {description}: {selector}", "DEBUG")
            return element
        except Exception as e:
            log(f"Selector not found {selector}: {e}", "DEBUG")
            continue
    return None

async def dump_page_info(page, prefix="debug"):
    """Dump page info for debugging"""
    try:
        html = await page.content()
        with open(f"{prefix}_{int(time.time())}.html", "w") as f:
            f.write(html)
        log(f"Saved page HTML to {prefix}.html", "DEBUG")
    except:
        pass

async def wait_for_verification_code(email_user, app_password, timeout=120):
    """Wait for 6-digit verification code via Gmail IMAP"""
    if not GMAIL_USER or not GMAIL_APP_PASS:
        log("Gmail credentials not configured, skipping email code wait", "WARN")
        return None
    
    log(f"Waiting for verification code via Gmail IMAP...")
    imap = GmailIMAP(GMAIL_USER, GMAIL_APP_PASS)
    
    # Time since script started - only look for codes after this
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=2)
    
    code = imap.wait_for_code(timeout=timeout, interval=5, since=since)
    
    if code:
        log(f"Got verification code: {code}")
        return code
    else:
        log("Timeout waiting for verification code", "ERROR")
        return None


# ============================================================
# ============================================================
async def signup_account(page, code, email, password, x_username=None):
    """Complete signup flow using Playwright"""
    try:
        # Go to page with code
        log(f"Navigating to https://blipcards.app/{code}")
        await page.goto(f"https://blipcards.app/{code}", wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_load_state("networkidle", timeout=15000)
        await page.wait_for_timeout(3000)
        
        # Debug: log current URL and title
        log(f"Page URL: {page.url}")
        log(f"Page title: {await page.title()}")
        
        # Wait for page to fully load
        await page.wait_for_timeout(3000)
        
        # The invitation URL is a landing page; open its signup CTA before checking for CAPTCHA.
        log("Opening the whitelist signup form...")
        landing_cta_opened = await wait_and_click(
            page,
            ['a.bl13', 'a.bl16', 'a.bl6', 'a:has-text("Join the whitelist")', 'a:has-text("Join whitelist")'],
            timeout=10000,
            description="landing-page Join whitelist CTA",
        )
        if not landing_cta_opened:
            log("Landing-page Join whitelist CTA not found; skipping this account.", "ERROR")
            return False
        await page.wait_for_timeout(1200)
        await dump_page_info(page, "page_load")

        # ============================================================
        # STEP 1: WAIT FOR MANUAL CAPTCHA COMPLETION
        # ============================================================
        log("Waiting for manual Altcha CAPTCHA...")
        captcha_solved = await AltchaSolver.solve_from_page(page)
        if not captcha_solved:
            log("Manual Altcha CAPTCHA was not completed", "ERROR")
            await dump_page_info(page, "captcha_failed")
            return False
        log("Manual CAPTCHA completed")
        await page.wait_for_timeout(2000)
        await dump_page_info(page, "after_captcha")

        # Step 2: Fill email
        log("Filling email...")
        filled = await wait_and_fill(page, EMAIL_SELECTORS, email, timeout=15000, description="email")
        if not filled:
            await dump_page_info(page, "email_not_found")
            log("Email field not found", "ERROR")
            return False
        await page.wait_for_timeout(500)

        # Step 3: Fill password
        log("Filling password...")
        filled = await wait_and_fill(page, PASSWORD_SELECTORS, password, timeout=10000, description="password")
        if not filled:
            await dump_page_info(page, "password_not_found")
            log("Password field not found", "ERROR")
            return False
        await page.wait_for_timeout(500)

        # Step 3: Click "Join whitelist" - this triggers code field to appear
        log("Clicking Join whitelist...")
        clicked = await wait_and_click(page, JOIN_SELECTORS, timeout=10000, description="Join button")
        if not clicked:
            await dump_page_info(page, "join_not_found")
            log("Join button not found", "ERROR")
            return False
        log("Clicked Join whitelist")
        await page.wait_for_timeout(3000)
        await dump_page_info(page, "after_join_click")

        # Step 4: Wait for code field to appear, then wait for code via Gmail IMAP
        log("Waiting for code field to appear...")
        code_field = await wait_for_element(page, CODE_SELECTORS, timeout=10000, description="code field")
        if not code_field:
            await dump_page_info(page, "code_field_not_appeared")
            log("Code field did not appear after clicking Join", "ERROR")
            return False
        
        log("Code field appeared, waiting for verification code via Gmail IMAP...")
        code = await wait_for_verification_code(GMAIL_USER, GMAIL_APP_PASS, timeout=120)
        if code:
            log(f"Filling verification code: {code}")
            filled = await wait_and_fill(page, CODE_SELECTORS, code, timeout=15000, description="verification code")
            if not filled:
                await dump_page_info(page, "code_not_found")
                log("Code input field not found", "ERROR")
                return False
            await page.wait_for_timeout(500)
        else:
            log("Could not get verification code", "ERROR")
            return False

        # Step 5: Submit
        log("Clicking submit...")
        clicked = await wait_and_click(page, SUBMIT_SELECTORS, timeout=10000, description="Submit button")
        if not clicked:
            await dump_page_info(page, "submit_not_found")
            log("Submit button not found", "ERROR")
            return False

        # Wait for signup to complete - MUST reach dashboard
        log("Waiting for signup completion...")
        signup_completed = False
        try:
            await page.wait_for_url("**/dashboard**", timeout=45000)
            await page.wait_for_timeout(3000)
            signup_completed = True
        except:
            # Check if we're already on dashboard
            if "dashboard" in page.url or await page.locator('text="Dashboard"').is_visible(timeout=5000):
                log("Already on dashboard")
                signup_completed = True
            else:
                log(f"Signup did not complete - dashboard not reached. Current URL: {page.url}", "ERROR")
                await dump_page_info(page, "signup_failed")
        
        if not signup_completed:
            log("Signup incomplete - dashboard not reached", "ERROR")
            return False

        # Auto-fill X username if provided; otherwise wait for manual entry.
        if not await manual_x_username_checkpoint(page, x_username):
            return False

        log("Signup completed successfully")
        return True

    except Exception as e:
        log(f"Signup failed: {e}", "ERROR")
        await dump_page_info(page, f"error_{int(time.time())}")
        return False

async def manual_x_username_checkpoint(page, x_username=None):
    """Auto-fill X username and click Save/Continue buttons."""
    username_selector = (
        '#blip-x-username, input[name="xUsername"], input[id="blip-x-username"], '
        'input[name*="username" i], input[id*="username" i], '
        'input[placeholder*="username" i], input[aria-label*="username" i], '
        'input[name*="handle" i], input[id*="handle" i], '
        'input[placeholder*="handle" i], input[aria-label*="handle" i]'
    )

    try:
        await page.wait_for_selector(username_selector, state="visible", timeout=60000)
    except Exception:
        log("No visible X username field appeared within 60 seconds; skipping checkpoint.", "WARN")
        return True

    fields = page.locator(username_selector)
    count = await fields.count()
    log(f"X username checkpoint: found {count} matching fields")

    if x_username:
        # Auto-fill the username
        for index in range(count):
            field = fields.nth(index)
            try:
                is_visible = await field.is_visible()
                is_enabled = await field.is_enabled()
                tag = await field.evaluate("el => el.tagName")
                type_attr = await field.get_attribute("type")
                placeholder = await field.get_attribute("placeholder")
                name_attr = await field.get_attribute("name")
                id_attr = await field.get_attribute("id")
                log(f"  Field {index}: visible={is_visible}, enabled={is_enabled}, tag={tag}, type={type_attr}, placeholder={placeholder}, name={name_attr}, id={id_attr}")
                if is_visible and is_enabled:
                    await field.fill(x_username)
                    log(f"Auto-filled X username: {x_username}")
                    await page.wait_for_timeout(500)
                    val = await field.input_value()
                    log(f"  Verified filled value: {val}")
                    break
            except Exception as e:
                log(f"  Field {index} error: {e}", "DEBUG")
                continue
        else:
            log("No visible/enabled X username field found to fill", "ERROR")
            return False

        # Click "Save X" button
        log("Clicking Save X button...")
        save_clicked = await wait_and_click(
            page,
            ['button:has-text("Save X")', 'button:has-text("Save x")', 'button:has-text("Save")'],
            timeout=15000,
            description="Save X button"
        )
        if not save_clicked:
            log("Save X button not found, trying Continue button...", "WARN")
        
        await page.wait_for_timeout(2000)

        # Click "Continue" button
        log("Clicking Continue button...")
        continue_clicked = await wait_and_click(
            page,
            ['button:has-text("Continue")', 'button:has-text("Next")', 'button:has-text("Proceed")'],
            timeout=15000,
            description="Continue button"
        )
        if continue_clicked:
            log("Continue button clicked, waiting for navigation...")
            await page.wait_for_timeout(3000)
        else:
            log("Continue button not found, may have auto-navigated", "WARN")

        return True

    # Fallback: wait for manual entry (original behavior)
    log("Enter your X username manually; script will continue once detected.")
    last_value = None
    stable_since = None
    loop = asyncio.get_running_loop()
    while True:
        current_value = ""
        try:
            for index in range(await fields.count()):
                field = fields.nth(index)
                if await field.is_visible():
                    current_value = (await field.input_value()).strip()
                    if current_value:
                        break
        except Exception:
            pass
        now = loop.time()
        if current_value and current_value == last_value:
            if stable_since is not None and now - stable_since >= 1.5:
                log("Manual X username detected; continuing.")
                return True
        elif current_value:
            last_value = current_value
            stable_since = now
        else:
            last_value = None
            stable_since = None
        await asyncio.sleep(0.5)


# ============================================================
# MAIN ORCHESTRATOR
# ============================================================
async def run_auto(code, target=0, delay=6.0, headless=True, proxy=None):
    """Main automation loop"""
    async with async_playwright() as p:
        # Launch browser with stealth args
        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--no-first-run",
                "--no-zygote",
                "--single-process",
                "--disable-blink-features=AutomationControlled",
            ] + ([f"--proxy-server={proxy}"] if proxy else [])
        )

        stats = {"ok": 0, "fail": 0}
        n = 0

        log(f"Starting auto bot - Target: {'unlimited' if target == 0 else target} - Delay: {delay}s")

        try:
            while True:
                n += 1
                log(f"[{n}] Starting account creation...")

                # Generate credentials
                email = f"user{rnd(10)}@gmail.com"
                pw_len = random.choice([16, 18, 20])
                password = rnd(pw_len)
                x_username = f"user{rnd(8)}"  # random X username

                # Randomize fingerprint per account
                ua = random.choice(UAS)
                viewport = random.choice(VIEWPORTS)
                timezone = random.choice(TIMEZONES)
                locale = random.choice(LOCALES)

                # Create NEW context per account (isolated cookies/storage)
                context = await browser.new_context(
                    user_agent=ua,
                    viewport=viewport,
                    timezone_id=timezone,
                    locale=locale,
                    device_scale_factor=random.choice([1, 1.25, 1.5, 2]),
                    is_mobile=False,
                    has_touch=False,
                    permissions=[],
                )

                # Inject stealth script
                await context.add_init_script(STEALTH_SCRIPT)

                # Create page for this account
                page = await context.new_page()
                page.set_default_timeout(30000)
                
                try:
                    success = await signup_account(page, code, email, password, x_username)
                    # X task is handled inside signup_account
                    
                    if success:
                        stats["ok"] += 1
                        save_account(email, password)
                        log(f"[{n}] ✓ Success - {email} - Total: {stats['ok']}")
                    else:
                        stats["fail"] += 1
                        log(f"[{n}] ✗ Failed - Total fails: {stats['fail']}")

                except Exception as e:
                    stats["fail"] += 1
                    log(f"[{n}] ✗ Error: {e}", "ERROR")
                finally:
                    await page.close()
                    await context.close()

                # Check target
                if target > 0 and stats["ok"] >= target:
                    log(f"Target reached: {target} accounts")
                    break

                # Delay between accounts
                await asyncio.sleep(delay + random.uniform(0, 2))

        except KeyboardInterrupt:
            log("Interrupted by user")
        finally:
            await browser.close()
            log(f"Done - Success: {stats['ok']}, Failed: {stats['fail']}")

def save_account(email, password):
    """Save account credentials to files"""
    record = {
        "email": email,
        "password": password,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    with open(OUT_FILE, "a") as f:
        f.write(f"{email}:{password}\n")
    
    with open(JSONL_FILE, "a") as f:
        f.write(json.dumps(record) + "\n")

# ============================================================
# CLI INTERFACE
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="Blip Cards Auto Script with Playwright")
    parser.add_argument("--code", help="Code (e.g., 4523F5)")
    parser.add_argument("--target", type=int, default=0, help="Number of accounts (0=unlimited)")
    parser.add_argument("--delay", type=float, default=6.0, help="Delay between accounts (seconds)")
    parser.add_argument("--headless", action="store_true", default=True, help="Run headless")
    parser.add_argument("--no-headless", action="store_false", dest="headless", help="Show browser")
    parser.add_argument("--proxy", help="Proxy URL (http://user:pass@ip:port)")
    parser.add_argument("--proxy-file", help="File with proxy list")
    
    args = parser.parse_args()

    # Get code
    code = args.code
    if not code:
        code = input("Code/link: ").strip()
    code = extract_code(code)
    if not code:
        print("Invalid code")
        return

    # Load proxies if file provided
    proxies = []
    if args.proxy_file:
        with open(args.proxy_file) as f:
            proxies = [l.strip() for l in f if l.strip() and not l.startswith("#")]

    # Run
    asyncio.run(run_auto(
        code=code,
        target=args.target,
        delay=args.delay,
        headless=args.headless,
        proxy=args.proxy
    ))

if __name__ == "__main__":
    main()
