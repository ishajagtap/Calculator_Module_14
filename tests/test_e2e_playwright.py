"""End-to-end tests using Playwright — simulates real browser interactions."""
import time
import pytest
from playwright.sync_api import Page, expect

# All E2E tests receive `live_server_url` from root conftest.py
# and `page` from pytest-playwright.

def _register_and_login(page: Page, live_server_url: str):
    """Helper to register a unique user and log them in."""
    unique = str(int(time.time() * 1000))
    username = f"user_{unique}"
    email = f"{username}@example.com"
    password = "password123"

    # Register
    page.goto(f"{live_server_url}/register")
    page.fill("#username", username)
    page.fill("#email", email)
    page.fill("#password", password)
    page.fill("#confirm-password", password)
    page.click("#submit-btn")
    
    # Wait for success message to ensure registration is complete
    expect(page.locator("#message")).to_have_class("success-msg")
    
    # Login
    page.goto(f"{live_server_url}/login")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("#login-btn")
    
    # Ensure login success and redirect
    expect(page.locator("#message")).to_have_class("success-msg")
    
    # Give a short moment for token to be stored
    page.wait_for_timeout(500)
    
    # Go to calculator
    page.goto(f"{live_server_url}/calculator")
    page.wait_for_load_state("networkidle")


def _calculate(page: Page, operation: str, a: str, b: str) -> None:
    """Fill the calculator form and submit."""
    page.select_option("#operation", operation)
    page.fill("#a", a)
    page.fill("#b", b)
    page.click("#submit-btn")
    # Wait for the result box to become visible
    page.wait_for_selector("#result-box.success", state="visible")


# ── BREAD Operations ────────────────────────────────────────────────────────────

def test_add_and_browse_calculation(page: Page, live_server_url: str):
    """Test Create (Add) and Read (Browse) calculation."""
    _register_and_login(page, live_server_url)
    
    # Add
    _calculate(page, "add", "15", "5")
    result_text = page.locator("#result").inner_text()
    assert "20" in result_text
    
    # Browse: Verify it appears in the history table
    expect(page.locator("#history-table")).to_be_visible()
    rows = page.locator("#history-body tr")
    expect(rows).to_have_count(1)
    
    row_text = rows.first.inner_text()
    assert "add" in row_text
    assert "15" in row_text
    assert "5" in row_text
    assert "20" in row_text


def test_edit_calculation(page: Page, live_server_url: str):
    """Test Edit calculation."""
    _register_and_login(page, live_server_url)
    
    # Add a calculation first
    _calculate(page, "sub", "20", "8")
    
    # Click Edit button
    page.locator(".btn-edit").first.click()
    
    # Verify form is populated
    expect(page.locator("#a")).to_have_value("20")
    expect(page.locator("#b")).to_have_value("8")
    expect(page.locator("#operation")).to_have_value("sub")
    
    # Update values
    page.fill("#b", "10")
    page.click("#submit-btn")
    
    # Wait for success
    page.wait_for_selector("#result-box.success", state="visible")
    
    # Wait for history to update with new result (20 - 10 = 10)
    page.wait_for_function("""
        () => {
            const row = document.querySelector('#history-body tr');
            if (!row) return false;
            const cells = row.querySelectorAll('td');
            return cells.length >= 4 && cells[3].textContent.includes('10');
        }
    """)
    
    # Verify history is updated (20 - 10 = 10)
    rows = page.locator("#history-body tr")
    expect(rows).to_have_count(1)
    row_text = rows.first.inner_text()
    assert "10" in row_text


def test_delete_calculation(page: Page, live_server_url: str):
    """Test Delete calculation."""
    _register_and_login(page, live_server_url)
    
    # Add a calculation
    _calculate(page, "multiply", "4", "4")
    
    # Wait for table to update
    rows = page.locator("#history-body tr")
    expect(rows).to_have_count(1)
    
    # Intercept confirm dialog and accept it
    page.on("dialog", lambda dialog: dialog.accept())
    
    # Click Delete button
    page.locator(".btn-danger").first.click()
    
    # Verify table row is removed
    expect(page.locator("#history-body tr")).to_have_count(0)
    expect(page.locator("#no-history")).to_be_visible()


# ── Negative Scenarios ────────────────────────────────────────────────────────

def test_division_by_zero_shows_error(page: Page, live_server_url: str):
    """Test division by zero handles error cleanly."""
    _register_and_login(page, live_server_url)
    
    page.select_option("#operation", "divide")
    page.fill("#a", "9")
    page.fill("#b", "0")
    page.click("#submit-btn")
    
    result_box = page.locator("#result-box")
    expect(result_box).to_have_class("error")
    assert "Cannot divide by zero" in page.locator("#result").inner_text()

def test_unauthorized_access_redirects(page: Page, live_server_url: str):
    """Test accessing calculator without token redirects to login."""
    page.goto(f"{live_server_url}/calculator")
    page.wait_for_load_state("networkidle")
    expect(page).to_have_url(f"{live_server_url}/login")
