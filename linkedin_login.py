"""Log in to LinkedIn once in a visible browser and save the session."""

from playwright.sync_api import sync_playwright

from settings import SESSION_FILE, env

LOGIN_URL = "https://www.linkedin.com/login"
LOGIN_TIMEOUT_MS = 5 * 60 * 1000


def login():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.goto(LOGIN_URL)

        email = env("LINKEDIN_EMAIL")
        password = env("LINKEDIN_PASSWORD")
        if email and password:
            try:
                page.fill("#username", email, timeout=5000)
                page.fill("#password", password, timeout=5000)
                page.click("button[type='submit']", timeout=5000)
            except Exception:
                print("Could not auto fill the form, please log in manually.")

        print("Complete any CAPTCHA or OTP in the browser window...")
        page.wait_for_selector("#global-nav", timeout=LOGIN_TIMEOUT_MS)
        context.storage_state(path=str(SESSION_FILE))
        print(f"Session saved to {SESSION_FILE.name}")
        browser.close()


if __name__ == "__main__":
    login()
