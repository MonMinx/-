from playwright.sync_api import sync_playwright

def verify_frontend():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Emulate Pixel 5 for mobile check
        context = browser.new_context(viewport={'width': 393, 'height': 851}, user_agent='Mozilla/5.0 (Linux; Android 11; Pixel 5)')
        page = context.new_page()

        try:
            print("Navigating to home...")
            page.goto("http://127.0.0.1:5000/")
            page.wait_for_load_state('networkidle')

            # 1. Verify Home & Mobile Elements
            print("Checking Mobile UI...")
            page.screenshot(path="/home/jules/verification/1_mobile_home.png")

            # Check Hamburger exists
            if page.is_visible('#hamburger-btn'):
                print("Hamburger menu visible.")

            # Check Bottom Nav exists
            if page.is_visible('.bottom-nav'):
                print("Bottom nav visible.")

            # 2. Verify Admin Modal (Need login first)
            print("Logging in...")
            page.goto("http://127.0.0.1:5000/login")
            page.fill('input[name="username"]', 'admin')
            page.fill('input[name="password"]', 'admin123')
            page.click('button[type="submit"]')
            page.wait_for_url("**/admin")

            print("Navigated to Admin Dashboard. Opening Add Staff Modal...")
            page.click('text=Staff') # Switch tab
            page.click('text=+ Add New Staff')
            page.wait_for_selector('#add-staff-modal', state='visible')
            page.screenshot(path="/home/jules/verification/2_admin_staff_modal.png")
            print("Staff Modal captured.")

            # Close staff modal
            page.click("#add-staff-modal button:has-text('Cancel')")

            # Open Schedule Modal
            print("Opening Schedule Modal via Calendar...")
            # Click a day in calendar (approx center)
            page.click('text=Schedule')
            page.click('.fc-daygrid-day-frame')
            page.wait_for_selector('#event-modal', state='visible')
            page.screenshot(path="/home/jules/verification/3_admin_schedule_modal.png")
            print("Schedule Modal captured.")

        except Exception as e:
            print(f"Error: {e}")
            page.screenshot(path="/home/jules/verification/error.png")
        finally:
            browser.close()

if __name__ == "__main__":
    verify_frontend()
