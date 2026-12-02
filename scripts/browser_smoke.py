"""Browser checks against disposable CI web server, never production."""

from playwright.sync_api import sync_playwright
from pathlib import Path
import os

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("BROWSER_EXECUTABLE"))
    for width, height in [(1440, 1000), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: (
                errors.append(message.text)
                if message.type == "error" and "Content Security Policy" in message.text
                else None
            ),
        )
        page.goto("http://127.0.0.1:5000/login")
        page.locator("[name=name]").fill("admin")
        page.locator("[name=password]").fill(os.environ["ADMIN_PASSWORD"])
        page.get_by_role("button", name="Anmelden").click()
        for path in [
            "/",
            "/batch",
            "/manage",
            "/analytics?year=2025",
            "/balance?year=2025",
            "/backup",
            "/security",
            "/tools",
            "/import",
            "/data",
            "/integration",
            "/integration/history",
            "/invoices",
            "/settings/general",
            "/settings/quality",
            "/settings/audit",
            "/backup/snapshots",
        ]:
            response = page.goto("http://127.0.0.1:5000" + path)
            assert response.status == 200, (path, response.status)
            assert not page.url.endswith("/login"), path
            if path.startswith("/analytics"):
                page.locator("canvas.dash-chart").first.wait_for()
                assert page.locator("canvas.dash-chart").first.evaluate(
                    "(c) => c.width > 0 && c.height > 0"
                )
                toggle = page.locator("#view-toggle")
                toggle.click()
                assert toggle.get_attribute("aria-pressed") == "true"
                toggle.click()
                assert toggle.get_attribute("aria-pressed") == "false"
                Path("browser-results").mkdir(exist_ok=True)
                page.screenshot(path=f"browser-results/analytics-{width}.png", full_page=True)
        page.goto("http://127.0.0.1:5000/manage")
        assert page.locator("#meter-picker").input_value().startswith("meter-")
        assert page.locator(".meter-panel:visible").count() == 1
        assert not errors, errors
        page.close()
    browser.close()
