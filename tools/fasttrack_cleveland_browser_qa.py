#!/usr/bin/env python3
"""Real Flutter Web visual smoke for the new Cleveland collection.

Screenshots are CI artifacts only, never committed painting assets.
The 1440px and 390px viewports exercise the actual compiled Flutter app.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/tmp/artdrift-fasttrack-app-qa")
OUT.mkdir(parents=True, exist_ok=True)

def browser_path():
    for browser in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(browser)
        if found:
            return found
    return None

def main():
    server = subprocess.Popen(
        ["python3", "-m", "http.server", "8765", "--bind", "127.0.0.1",
         "--directory", str(ROOT / "build/web")],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    result = []
    try:
        time.sleep(1.5)
        with sync_playwright() as playwright:
            kwargs = {"headless": True, "args": [
                "--no-sandbox", "--disable-dev-shm-usage",
                "--enable-unsafe-swiftshader",
            ]}
            found = browser_path()
            if found:
                kwargs["executable_path"] = found
            browser = playwright.chromium.launch(**kwargs)
            for name, width, height in (
                ("desktop", 1440, 900), ("mobile", 390, 844),
            ):
                page = browser.new_page(viewport={"width": width,
                                      "height": height}, device_scale_factor=1)
                faults = []
                page.on("pageerror", lambda e: faults.append(str(e)))
                page.goto("http://127.0.0.1:8765/",
                          wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(9000)
                page.screenshot(path=str(OUT / (name + "_home.png")))
                if faults:
                    raise RuntimeError(f"Flutter Web uncaught {name}: {faults[:3]}")
                # Search is the large centered top control in Art Drift.
                page.mouse.click(width * .50, 20)
                page.wait_for_timeout(1300)
                page.screenshot(path=str(OUT / (name + "_search_sheet.png")))
                # Tap the exact reviewed fast-track row at its visible center.
                # Flutter CanvasKit text lacks browser DOM semantics until
                # accessibility is enabled; pointer coordinates are stable
                # for these fixed QA screen sizes.
                row_center_x = width * .50
                row_center_y = 415 if name == "desktop" else 415
                page.mouse.click(row_center_x, row_center_y)
                page.wait_for_timeout(6500)
                page.screenshot(path=str(OUT / (name + "_300_canvas.png")))
                # Browser DOM semantics is best-effort; pixel capture of
                # Flutter CustomPaint remains authoritative for visual QA.
                semantics = page.locator("flt-semantics").count()
                result.append({"viewport": name, "size": [width,height],
                               "errors": len(faults),
                               "semantics_nodes": semantics,
                               "screenshot_home": name + "_home.png",
                               "screenshot_search": name + "_search_sheet.png",
                               "screenshot_canvas": name + "_300_canvas.png"})
                page.close()
            browser.close()
        (OUT / "qa_report.json").write_text(json.dumps(result, indent=2))
        print("FASTTRACK_REAL_FLUTTER_VISUAL_SMOKE_PASS",
              json.dumps(result), flush=True)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()

if __name__ == "__main__":
    main()
