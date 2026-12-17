"""Known, intentional defects of SauceDemo's special user types.

Each test asserts the defect is present, so a failure here means the user
type no longer behaves as documented (or the site changed). Behaviors are
taken from the SauceDemo source: https://github.com/saucelabs/sample-app-web
"""
import time

import pytest
from pages.login_page import LoginPage
from pages.inventory_page import InventoryPage
from pages.cart_page import CartPage
from pages.checkout_step_one_page import CheckoutStepOnePage
from pages.checkout_step_two_page import CheckoutStepTwoPage

# The inventory page busy-waits for 5 seconds for performance_glitch_user.
GLITCH_MIN_SECONDS = 4.5


def _go_to_checkout(page, items):
    inventory = InventoryPage(page)
    for item in items:
        inventory.add_item_to_cart(item)
    inventory.go_to_cart()
    CartPage(page).proceed_to_checkout()
    return CheckoutStepOnePage(page)


# --- error_user -------------------------------------------------------------

@pytest.mark.user_behavior
def test_error_user_last_name_cannot_be_entered(login_as):
    page = login_as("error")
    step_one = _go_to_checkout(page, ["Sauce Labs Backpack"])
    step_one.fill_info("Leena", "Deore", "411027")
    assert step_one.get_last_name_value() == ""


@pytest.mark.user_behavior
def test_error_user_skips_last_name_validation(login_as, load_checkout_info):
    page = login_as("error")
    step_one = _go_to_checkout(page, ["Sauce Labs Backpack"])
    info = load_checkout_info["valid"]
    step_one.fill_info(info["firstName"], info["lastName"], info["postalCode"])
    step_one.continue_checkout()
    assert CheckoutStepTwoPage.URL_PATH in page.url


@pytest.mark.user_behavior
def test_error_user_finish_does_not_complete_order(login_as, load_checkout_info):
    page = login_as("error")
    step_one = _go_to_checkout(page, ["Sauce Labs Backpack"])
    info = load_checkout_info["valid"]
    step_one.fill_info(info["firstName"], info["lastName"], info["postalCode"])
    step_one.continue_checkout()

    step_two = CheckoutStepTwoPage(page)
    step_two.finish()
    page.wait_for_timeout(1000)
    assert CheckoutStepTwoPage.URL_PATH in page.url
    assert "checkout-complete" not in page.url


@pytest.mark.user_behavior
@pytest.mark.parametrize("item", ["Sauce Labs Bolt T-Shirt", "Sauce Labs Fleece Jacket"])
def test_error_user_cannot_add_some_items(login_as, item):
    page = login_as("error")
    inventory = InventoryPage(page)
    inventory.add_item_to_cart(item)
    assert not inventory.is_item_in_cart(item)
    assert inventory.get_cart_badge_count() == 0


@pytest.mark.user_behavior
def test_error_user_cannot_remove_backpack(login_as):
    page = login_as("error")
    inventory = InventoryPage(page)
    inventory.add_item_to_cart("Sauce Labs Backpack")
    assert inventory.get_cart_badge_count() == 1
    inventory.remove_item_from_cart("Sauce Labs Backpack")
    assert inventory.get_cart_badge_count() == 1


@pytest.mark.user_behavior
def test_error_user_sorting_shows_error_and_does_not_sort(login_as):
    page = login_as("error")
    inventory = InventoryPage(page)
    names_before = inventory.get_all_item_names()

    messages = []

    def _on_dialog(dialog):
        messages.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", _on_dialog)
    inventory.sort_by("za")
    page.wait_for_timeout(500)

    assert any("Sorting is broken" in m for m in messages)
    assert inventory.get_all_item_names() == names_before


# --- visual_user ------------------------------------------------------------

@pytest.mark.user_behavior
def test_visual_user_prices_do_not_match_catalog(login_as, load_products):
    page = login_as("visual")
    inventory = InventoryPage(page)
    expected = {p["name"]: p["price"] for p in load_products["products"]}
    shown = dict(zip(inventory.get_all_item_names(), inventory.get_all_item_prices()))
    mismatched = [name for name, price in shown.items() if price != expected[name]]
    assert mismatched, "visual_user should show prices that differ from the catalog"


@pytest.mark.user_behavior
def test_visual_user_first_product_image_is_broken(login_as):
    page = login_as("visual")
    srcs = InventoryPage(page).get_all_item_image_srcs()
    assert "sl-404" in srcs[0]
    assert not any("sl-404" in src for src in srcs[1:])


@pytest.mark.user_behavior
def test_visual_user_layout_is_misaligned(login_as):
    page = login_as("visual")
    inventory = InventoryPage(page)
    name_classes = inventory.get_all_item_name_classes()
    button_classes = inventory.get_all_item_button_classes()
    assert [i for i, c in enumerate(name_classes) if "align_right" in c] == [2, 3]
    assert "btn_inventory_misaligned" in button_classes[5]


@pytest.mark.user_behavior
def test_visual_user_checkout_button_is_misplaced(login_as):
    page = login_as("visual")
    InventoryPage(page).go_to_cart()
    assert "btn_visual_failure" in CartPage(page).get_checkout_button_class()


@pytest.mark.user_behavior
def test_standard_user_has_no_visual_defects(logged_in_page, load_products):
    inventory = InventoryPage(logged_in_page)
    expected = {p["name"]: p["price"] for p in load_products["products"]}
    shown = dict(zip(inventory.get_all_item_names(), inventory.get_all_item_prices()))
    assert shown == expected
    assert not any("sl-404" in src for src in inventory.get_all_item_image_srcs())


# --- performance_glitch_user ------------------------------------------------

@pytest.mark.user_behavior
def test_performance_glitch_user_login_is_slow(page, load_users):
    login = LoginPage(page)
    login.navigate()
    user = load_users["glitch"]

    start = time.monotonic()
    login.login(user["username"], user["password"])
    inventory = InventoryPage(page)
    inventory.inventory_items.first.wait_for(state="visible", timeout=30000)
    elapsed = time.monotonic() - start

    assert elapsed >= GLITCH_MIN_SECONDS, f"login took only {elapsed:.2f}s"
    assert inventory.get_item_count() == 6
