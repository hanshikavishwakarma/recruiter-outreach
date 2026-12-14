"""Search LinkedIn posts from the last 24 hours and collect recruiter emails."""

import re
from contextlib import contextmanager
from urllib.parse import quote, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

import database
from client_config import (BENCH_PHRASES, CANDIDATE_ROLES, NON_USA_INDICATORS,
                           OTHER_DOMAINS, US_STATE_CODES, USA_TERMS)
from settings import SESSION_FILE, now_text

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
TITLE_PATTERN = re.compile(
    r"^\W*(?:role|job title|title|position|hiring(?: for)?|looking for|"
    r"urgent requirement(?: for)?)\s*[:\-–]\s*(.+)", re.IGNORECASE)

CARD_SELECTOR = "div.feed-shared-update-v2, div[role='listitem']"
MENU_SELECTOR = "button[aria-label*='control menu for post']"
SCROLL_COUNT = 6


def has_word(text, word):
    """Whole word match, so that 'india' does not match 'Indiana'."""
    pattern = rf"(?<![a-z0-9]){re.escape(word.lower())}(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


def is_usa_job(text):
    if any(has_word(text, place) for place in NON_USA_INDICATORS):
        return False
    if any(has_word(text, term) for term in USA_TERMS):
        return True
    # "Reston, VA" style locations, or a capital US
    codes = "|".join(US_STATE_CODES)
    return re.search(rf",\s*(?:{codes})\b|\bUS\b", text) is not None


def job_titles(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    titles = [m.group(1) for line in lines if (m := TITLE_PATTERN.match(line))]
    return titles or lines[:1]


def is_role_mismatch(text, candidate_roles):
    wanted = " ".join(candidate_roles).lower()
    for title in job_titles(text):
        for domain in OTHER_DOMAINS:
            if has_word(title, domain) and not has_word(wanted, domain):
                return True
    return False


def matches_strict_filter(text, config):
    """Return 'ok', 'mismatched_role' or None (post should be ignored)."""
    lowered = text.lower()
    blocked = BENCH_PHRASES + config["exclusion_keywords"]
    if any(phrase in lowered for phrase in blocked):
        return None
    if not is_usa_job(text):
        return None
    if is_role_mismatch(text, config["search_roles"]):
        return "mismatched_role"
    return "ok"


def extract_email(card, text):
    soup = BeautifulSoup(card.inner_html(), "html.parser")
    for link in soup.select("a[href^='mailto:']"):
        address = link["href"][len("mailto:"):].split("?")[0]
        if EMAIL_PATTERN.fullmatch(address):
            return address
    for word in text.split():
        match = EMAIL_PATTERN.search(word)
        if match:
            return match.group(0).rstrip(".")
    return None


def recruiter_name(card):
    """Name from the author's /in/ profile link."""
    links = card.query_selector_all("a[href*='/in/']")
    for link in links:
        lines = link.inner_text().strip().splitlines()
        if lines:
            return lines[0].strip()
    if links:
        slug = links[0].get_attribute("href").split("/in/")[1].split("/")[0]
        return slug.replace("-", " ").title()
    return "Recruiter"


def copy_post_link(page, card):
    """LinkedIn hides post URLs, so use the 'Copy link' menu option."""
    try:
        card.evaluate("el => el.scrollIntoView({block: 'center'})")
        page.evaluate("() => navigator.clipboard.writeText('')")
        card.query_selector(MENU_SELECTOR).click()
        page.get_by_text("Copy link").first.click(timeout=4000)
        page.wait_for_timeout(500)
        url = page.evaluate("() => navigator.clipboard.readText()")
        parts = urlsplit(url)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    except Exception:
        page.keyboard.press("Escape")
        return ""


def search_url(role):
    query = f'{role} + C2C -hotlist -fulltime -"available consultants" -Bench'
    return ("https://www.linkedin.com/search/results/content/"
            f"?keywords={quote(query)}"
            "&datePosted=%22past-24h%22&sortBy=%22date_posted%22"
            "&geoUrn=%5B%22103644278%22%5D")


def load_all_posts(page):
    for _ in range(SCROLL_COUNT):
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(2000)
        for button in page.get_by_text(re.compile(r"see more", re.I)).all():
            try:
                button.click(timeout=1000)
            except Exception:
                pass  # hidden or already expanded


@contextmanager
def linkedin_page(headless=True):
    if not SESSION_FILE.exists():
        raise RuntimeError("No LinkedIn session. Run option 2 first.")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        context = browser.new_context(
            storage_state=str(SESSION_FILE),
            permissions=["clipboard-read", "clipboard-write"],
        )
        try:
            yield context.new_page()
        finally:
            browser.close()


def scrape_role(page, role, config):
    page.goto(search_url(role), wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    if "/login" in page.url or "checkpoint" in page.url:
        raise RuntimeError("LinkedIn session expired. Run option 2 again.")
    load_all_posts(page)

    cards = page.query_selector_all(CARD_SELECTOR)
    if not cards:
        print("  No post cards found. LinkedIn may have changed its layout.")

    results = []
    for card in cards:
        text = card.inner_text()
        email = extract_email(card, text)
        if not email:
            continue
        verdict = matches_strict_filter(text, config)
        if verdict is None:
            continue
        results.append({
            "recruiter_name": recruiter_name(card),
            "recruiter_email": email,
            "role": role,
            "post_url": copy_post_link(page, card),
            "job_description": text,
            "email_sent_status": "pending" if verdict == "ok" else verdict,
            "timestamp": now_text(),
        })
    return results


def scrape_candidate(page, candidate_key):
    config = CANDIDATE_ROLES[candidate_key]
    total = 0
    for role in config["search_roles"]:
        print(f"Searching: {role}")
        found = scrape_role(page, role, config)
        added = database.add_recruiters(found)
        print(f"  {len(found)} matching posts, {added} new")
        total += added
    return total
