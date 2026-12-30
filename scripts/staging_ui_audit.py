"""Browser smoke tests against disposable local sample-only staging."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

FRONT = os.environ.get("STAGING_FRONTEND_URL", "http://127.0.0.1:5175")
BACK = os.environ.get("STAGING_BACKEND_URL", "http://127.0.0.1:8000")
assert FRONT.startswith("http://127.0.0.1:") and BACK.startswith("http://127.0.0.1:")
AXE = Path("smartpyq-frontend/node_modules/axe-core/axe.min.js")
out = Path("tmp/staging-audit")
out.mkdir(parents=True, exist_ok=True)
checks, scans, errors = [], [], []
with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    context.add_init_script("localStorage.setItem('smartpyq_intro_seen','true')")
    page = context.new_page()
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    catalog = context.request.get(BACK + "/api/v1/papers/catalog")
    assert catalog.ok
    data = catalog.json()
    assert data["sample_count"] > 0 and data["non_sample_count"] == 0
    papers = context.request.get(BACK + "/api/v1/papers/")
    assert papers.ok
    rows = papers.json()
    if isinstance(rows, dict):
        rows = rows.get("papers", rows.get("items", []))
    assert rows
    first_id = rows[0]["id"]
    routes = ["/", "/pyq", "/search", f"/paper/{first_id}", "/ai"]
    for width in [320, 360, 390, 430, 768, 1024, 1280, 1440, 1920]:
        page.set_viewport_size({"width": width, "height": 900})
        for route in routes:
            page.goto(FRONT + route, wait_until="domcontentloaded")
            page.get_by_text("Sample-only staging preview", exact=False).wait_for(timeout=20000)
            page.locator("#main-content").wait_for()
            page.wait_for_timeout(600)
            width_actual = page.evaluate("document.documentElement.scrollWidth")
            checks.append({"route": route, "width": width, "scroll_width": width_actual, "ok": width_actual <= width + 1})
            if route == "/":
                page.get_by_role("heading", name="Your Exams. Your Strategy.").wait_for()
            if width in (390, 1440):
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=str(out / f"{route.replace('/', '_') or 'home'}-{width}.png"), full_page=True)
                if AXE.exists():
                    page.add_script_tag(path=str(AXE))
                    scan = page.evaluate("async () => (await axe.run()).violations.map(({id,impact,nodes})=>({id,impact,count:nodes.length}))")
                    scans.append({"route":route,"width":width,"violations":scan})
    browser.close()
result = {"layout": checks, "accessibility": scans, "javascript_errors": errors}
(out / "browser-audit.json").write_text(json.dumps(result, indent=2))
print(f"Staging UI: {len(checks)} viewport checks, {len(scans)} axe scans, {len(errors)} JavaScript errors")
print(json.dumps({"overflow":[c for c in checks if not c["ok"]],"axe":[s for s in scans if s["violations"]]}, indent=2))
assert all(c["ok"] for c in checks), "Horizontal page overflow"
assert not errors, errors
