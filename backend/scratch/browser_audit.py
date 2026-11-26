import json
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

SCREENSHOTS_DIR = Path("C:/Users/Abubackar Siddiq S/.gemini/antigravity/brain/2f0f476e-b515-4bc1-a409-59e94ccef718/audit_screenshots")
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

report = {
    "console_errors": [],
    "console_warnings": [],
    "console_logs": [],
    "network_failures": [],
    "network_requests": [],
    "tabs_tested": {},
    "interactions": {},
    "viewports_tested": {},
    "visual_defects": [],
    "overall_status": "PENDING",
}

def log_console(msg):
    text = f"[{msg.type}] {msg.text}"
    if msg.type == "error":
        report["console_errors"].append(text)
    elif msg.type == "warning":
        report["console_warnings"].append(text)
    else:
        report["console_logs"].append(text)

def log_response(response):
    if response.status >= 400:
        report["network_failures"].append({
            "url": response.url,
            "status": response.status,
            "status_text": response.status_text,
        })
    report["network_requests"].append({
        "url": response.url,
        "status": response.status,
    })

def run_audit():
    with sync_playwright() as p:
        print("Launching browser...")
        # Use system Chrome or bundled Chromium
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
            print("Launched Chrome successfully.")
        except Exception as e:
            print(f"Channel chrome failed ({e}), falling back to default chromium...")
            browser = p.chromium.launch(headless=True)

        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("console", log_console)
        page.on("response", log_response)

        print("Navigating to http://127.0.0.1:5173/...")
        page.goto("http://127.0.0.1:5173/", wait_until="domcontentloaded")
        # Wait for handshake to finish and main cockpit to mount
        page.wait_for_selector(".cockpit-tab-pill", timeout=15000)
        time.sleep(1)

        # 1. Initial Load Verification
        screenshot_initial = str(SCREENSHOTS_DIR / "01_initial_load.png")
        page.screenshot(path=screenshot_initial, full_page=True)
        report["tabs_tested"]["initial_load"] = {
            "screenshot": screenshot_initial,
            "url": page.url,
            "title": page.title(),
        }

        # Check if bootstrap token screen is visible
        has_token_prompt = page.locator("text='authorization token'").count() > 0 or page.locator("text='Unlock'").count() > 0
        if has_token_prompt:
            report["visual_defects"].append("Bootstrap authorization token lock screen is still displayed on initial load.")
        else:
            print("Verified: Zero bootstrap token prompt on initial load.")

        # 2. Inspect Navigation Tabs
        tabs = [
            ("Laptop Live & Control", "02_tab_laptop.png", "laptop"),
            ("Chat Only", "03_tab_chat.png", "chat"),
            ("Automation Center", "03b_tab_automations.png", "automations"),
            ("OpenJarvis Engine", "04_tab_jarvis.png", "jarvis"),
            ("Browser Workspace", "05_tab_browser.png", "browser"),
            ("Files & Knowledge", "06_tab_files.png", "files"),
            ("Profile & Memory", "07_tab_profile.png", "profile"),
            ("Multi-Key Matrix", "08_tab_keys.png", "keys"),
        ]

        for tab_label, filename, tab_id in tabs:
            print(f"Testing tab: {tab_label}...")
            tab_btn = page.locator(f"button.cockpit-tab-pill:has-text('{tab_label}')")
            if tab_btn.count() > 0:
                tab_btn.first.click()
                time.sleep(0.8)
                shot_path = str(SCREENSHOTS_DIR / filename)
                page.screenshot(path=shot_path, full_page=True)
                report["tabs_tested"][tab_id] = {
                    "label": tab_label,
                    "clicked": True,
                    "screenshot": shot_path,
                }
            else:
                report["visual_defects"].append(f"Tab button '{tab_label}' not found in top navigation.")
                report["tabs_tested"][tab_id] = {"label": tab_label, "clicked": False}

        # 2b. Test Automation Center sub-tabs & React Flow canvas
        print("Testing Automation Center sub-tabs...")
        auto_tab = page.locator("button.cockpit-tab-pill:has-text('Automation Center')")
        if auto_tab.count() > 0:
            auto_tab.first.click()
            time.sleep(1)

            # Test Templates sub-tab
            tpl_btn = page.locator("button.auto-tab-btn:has-text('Pre-built Templates')")
            if tpl_btn.count() > 0:
                tpl_btn.first.click()
                time.sleep(0.6)
                page.screenshot(path=str(SCREENSHOTS_DIR / "03c_auto_templates.png"), full_page=True)

            # Test Email Assistant sub-tab
            email_btn = page.locator("button.auto-tab-btn:has-text('Email Assistant')")
            if email_btn.count() > 0:
                email_btn.first.click()
                time.sleep(0.6)
                page.screenshot(path=str(SCREENSHOTS_DIR / "03d_auto_email.png"), full_page=True)

            # Test Workflow Builder with React Flow
            builder_btn = page.locator("button.auto-tab-btn:has-text('Workflow Builder')")
            if builder_btn.count() > 0:
                builder_btn.first.click()
                time.sleep(0.8)
                page.screenshot(path=str(SCREENSHOTS_DIR / "03e_auto_builder_canvas.png"), full_page=True)
                has_canvas = page.locator(".react-flow").count() > 0 or page.locator(".flow-canvas-container").count() > 0
                report["interactions"]["automation_builder"] = {"canvas_rendered": has_canvas}

        # 3. Test OpenJarvis CodeAct Sandbox Interaction
        print("Testing OpenJarvis CodeAct interaction...")
        page.locator("button.cockpit-tab-pill:has-text('OpenJarvis Engine')").first.click()
        time.sleep(0.5)

        # Click preset
        preset_btn = page.locator("button.preset-chip:has-text('Math Factorials')")
        if preset_btn.count() > 0:
            preset_btn.first.click()
            time.sleep(0.3)

        # Click Execute CodeAct
        exec_btn = page.locator("button.btn-primary:has-text('Execute CodeAct')")
        if exec_btn.count() > 0:
            exec_btn.first.click()
            time.sleep(1.5)
            shot_codeact = str(SCREENSHOTS_DIR / "09_codeact_executed.png")
            page.screenshot(path=shot_codeact, full_page=True)
            output_box = page.locator(".codeact-output-box")
            report["interactions"]["codeact"] = {
                "executed": True,
                "has_output_box": output_box.count() > 0,
                "screenshot": shot_codeact,
            }
        else:
            report["visual_defects"].append("CodeAct Execute button not found.")

        # 4. Test Chat Tab & Composer
        print("Testing Chat tab...")
        page.locator("button.cockpit-tab-pill:has-text('Chat Only')").first.click()
        time.sleep(0.5)
        composer = page.locator(".composer-textarea")
        if composer.count() > 0:
            composer.fill("Hello LAPTOP AI, testing audit.")
            report["interactions"]["chat_composer"] = {"found": True, "filled": True}
        else:
            report["visual_defects"].append("Chat composer textarea not found.")

        # 5. Test Settings Modal
        print("Testing Settings modal...")
        settings_btn = page.locator("button:has-text('Settings & API Keys')")
        if settings_btn.count() > 0:
            settings_btn.first.click()
            time.sleep(0.5)
            shot_settings = str(SCREENSHOTS_DIR / "10_settings_modal.png")
            page.screenshot(path=shot_settings, full_page=True)
            report["interactions"]["settings_modal"] = {
                "opened": True,
                "screenshot": shot_settings,
            }
            # Close modal
            close_btn = page.locator(".modal-header button.btn-icon")
            if close_btn.count() > 0:
                close_btn.first.click()
                time.sleep(0.4)
                report["interactions"]["settings_modal"]["closed"] = True
        else:
            report["visual_defects"].append("Settings button not found in sidebar.")

        # 6. Test Responsive Viewports
        print("Testing viewports...")
        # Tablet
        page.set_viewport_size({"width": 768, "height": 1024})
        time.sleep(0.5)
        shot_tablet = str(SCREENSHOTS_DIR / "11_viewport_tablet.png")
        page.screenshot(path=shot_tablet, full_page=True)
        report["viewports_tested"]["tablet"] = {"width": 768, "height": 1024, "screenshot": shot_tablet}

        # Mobile
        page.set_viewport_size({"width": 375, "height": 667})
        time.sleep(0.5)
        shot_mobile = str(SCREENSHOTS_DIR / "12_viewport_mobile.png")
        page.screenshot(path=shot_mobile, full_page=True)
        report["viewports_tested"]["mobile"] = {"width": 375, "height": 667, "screenshot": shot_mobile}

        browser.close()

    report["overall_status"] = "PASSED" if len(report["visual_defects"]) == 0 and len(report["console_errors"]) == 0 else "DEFECTS_FOUND"
    
    out_json = str(SCREENSHOTS_DIR / "audit_report.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"AUDIT_COMPLETE: {out_json}")
    print(f"Overall Status: {report['overall_status']}")
    print(f"Console Errors: {len(report['console_errors'])}")
    print(f"Network Failures: {len(report['network_failures'])}")
    print(f"Visual Defects: {len(report['visual_defects'])}")

if __name__ == "__main__":
    run_audit()
