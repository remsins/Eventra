from pathlib import Path
import os
import re

from playwright.sync_api import sync_playwright


BASE_URL = "http://127.0.0.1:5173"
DEMO_PASSWORD = os.environ["SCREENSHOT_DEMO_PASSWORD"]
OUTPUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "screenshots"


def capture_screenshots() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": 1440, "height": 1000},
            device_scale_factor=1,
        )

        page.goto(BASE_URL, wait_until="networkidle", timeout=60000)
        page.screenshot(
            path=str(OUTPUT_DIR / "01-discover-landing.png"),
            full_page=True,
        )

        # Customer journey: authenticate, inspect event details, and view bookings.
        page.locator(".site-nav-login").click()
        page.locator(".auth-card").wait_for(state="visible")
        page.locator('input[name="email"]').fill("screenshot.attendee@example.com")
        page.locator('input[name="password"]').fill(DEMO_PASSWORD)
        page.locator(".auth-submit").click()
        page.locator(".live-events-grid .live-event-card").first.wait_for(
            state="visible",
            timeout=30000,
        )
        page.screenshot(
            path=str(OUTPUT_DIR / "02-event-discovery.png"),
            full_page=True,
        )

        page.locator(".live-event-review-button").first.click()
        page.locator(".event-details-modal").wait_for(state="visible")
        page.screenshot(
            path=str(OUTPUT_DIR / "03-event-details.png"),
            full_page=True,
        )
        page.locator(".event-details-modal .booking-modal-secondary").click()

        page.get_by_role("button", name="My Bookings").click()
        page.locator(".booking-card").first.wait_for(state="visible", timeout=30000)
        page.screenshot(
            path=str(OUTPUT_DIR / "04-my-bookings.png"),
            full_page=True,
        )

        page.get_by_role("button", name="Account").click()
        page.locator(".account-page").wait_for(state="visible")
        page.screenshot(
            path=str(OUTPUT_DIR / "05-account-settings.png"),
            full_page=True,
        )

        # Administrator journey: sign out and authenticate with the disposable CI admin.
        page.locator(".site-nav-login").click()
        page.locator(".site-nav-login").wait_for(state="visible")
        page.locator(".site-nav-login").click()
        page.locator(".auth-card").wait_for(state="visible")
        page.locator('input[name="email"]').fill("screenshot.admin@example.com")
        page.locator('input[name="password"]').fill(DEMO_PASSWORD)
        page.locator(".auth-submit").click()
        page.locator(".site-nav-admin").wait_for(state="visible", timeout=30000)
        page.locator(".site-nav-admin").click()
        page.locator(".admin-dashboard").wait_for(state="visible")
        page.locator(".admin-sales-table tbody tr").first.wait_for(
            state="visible",
            timeout=30000,
        )
        page.screenshot(
            path=str(OUTPUT_DIR / "06-admin-dashboard.png"),
            full_page=True,
        )

        browser.close()

    files = sorted(OUTPUT_DIR.glob("*.png"))
    expected = 6
    if len(files) != expected:
        raise RuntimeError(f"Expected {expected} screenshots, generated {len(files)}.")
    print("Generated application screenshots:")
    for file in files:
        print(f"- {file.name} ({file.stat().st_size} bytes)")


if __name__ == "__main__":
    capture_screenshots()
