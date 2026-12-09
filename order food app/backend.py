"""
backend.py - the BACK-END of the food ordering app.

Everything about data lives here: saving data to a plain JSON file, saving
uploaded photos, input validation and the billing math. The front-end
(frontend.py) never touches files itself; it only calls functions in here.

No database and no external libraries are needed - only Python's standard library.

Two ways to use this file:
    streamlit run frontend.py     the graphical app (it imports this file)
    python backend.py             a text-menu version of the same app
"""
import hmac
import json
import math
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_PATH = BASE_DIR / "food_app.json"
UPLOAD_DIR = BASE_DIR / "uploads"

CURRENCY = "$"          # change to ₱, ₩, RM, ... for your country
DELIVERY_FEE = 49.00
TAX_RATE = 0.12         # 12% tax / VAT

PLACE_KINDS = ("Place", "Landmark")
PHOTO_TYPES = ("png", "jpg", "jpeg", "webp")
TABLES = ("places", "restaurants", "menu_items")

_lock = threading.RLock()   # the web app can run several requests at once


# ---------------------------------------------------------------- storage (JSON file)
#
# The file looks like this:
#   {"next_id": {"places": 3, ...},
#    "places": [{"id": 1, "name": ..., "kind": ..., "photo": ...}],
#    "restaurants": [...], "menu_items": [...],
#    "orders": [{"id": 1, "customer": ..., "items": [{"name", "price", "qty"}], ...}]}
#
# Orders keep their OWN copy of names and prices, so editing or deleting a
# menu item later never changes an old bill.

def empty_data():
    return {"next_id": {"places": 1, "restaurants": 1, "menu_items": 1, "orders": 1},
            "places": [], "restaurants": [], "menu_items": [], "orders": []}


def load_data():
    """Read the whole JSON file (or an empty data set if it does not exist yet)."""
    with _lock:
        if not DATA_PATH.exists():
            return empty_data()
        try:
            data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Could not read {DATA_PATH.name} ({error}). "
                               "Fix or rename that file and start again.") from error
        for key, value in empty_data().items():       # tolerate a hand-edited file
            data.setdefault(key, value)
        return data


def save_data(data):
    """Write to a temporary file first, then swap it in, so a crash can't corrupt the data."""
    with _lock:
        temp = DATA_PATH.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, DATA_PATH)


@contextmanager
def transaction():
    """Load the data, let the caller change it, and save - but only if no error happened."""
    with _lock:
        data = load_data()
        yield data
        save_data(data)


def new_id(data, table):
    number = data["next_id"][table]
    data["next_id"][table] = number + 1
    return number


def find(rows, row_id):
    """Return the row with this id, or None."""
    return next((row for row in rows if row["id"] == row_id), None)


def init_db():
    """Create the folders (and sample data the very first time the app runs)."""
    UPLOAD_DIR.mkdir(exist_ok=True)
    if not DATA_PATH.exists():
        save_data(empty_data())
        add_sample_data()


def add_sample_data():
    city = add_place("City Center", "Place")
    tower = add_place("Clock Tower", "Landmark")
    burger = add_restaurant("Burger Barn", city)
    noodle = add_restaurant("Noodle House", tower)
    add_menu_item(burger, "Classic Burger", 120)
    add_menu_item(burger, "Fries", 60)
    add_menu_item(burger, "Iced Tea", 45)
    add_menu_item(noodle, "Beef Noodle Soup", 150)
    add_menu_item(noodle, "Dumplings (6 pcs)", 90)


# ---------------------------------------------------------------- validation & photos

def required(text, label):
    text = (text or "").strip()
    if not text:
        raise ValueError(f"{label} is required.")
    return text


def valid_price(price):
    try:
        price = float(price)
    except (TypeError, ValueError):
        raise ValueError("Price must be a number.") from None
    if math.isnan(price) or math.isinf(price):
        raise ValueError("Price must be a number.")
    if price < 0:
        raise ValueError("Price cannot be negative.")
    return round(price, 2)


def check_unique_place(data, name):
    if any(p["name"].casefold() == name.casefold() for p in data["places"]):
        raise ValueError("That name already exists.")


def save_photo(filename, data):
    """Save uploaded image bytes into uploads/ and return the stored file name.

    We make up our own random file name, so a user can never pick the path.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in PHOTO_TYPES:
        raise ValueError("Photo must be one of: " + ", ".join(PHOTO_TYPES))
    UPLOAD_DIR.mkdir(exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    (UPLOAD_DIR / stored_name).write_bytes(data)
    # ponytail: replaced/deleted photos stay in uploads/; add cleanup if disk space matters
    return stored_name


def photo_path(stored_name):
    return str(UPLOAD_DIR / stored_name)


def set_photo(table, row_id, photo):
    """Replace the photo of a place, restaurant or menu item."""
    if table not in TABLES:
        raise ValueError("Unknown table.")
    if not photo:
        raise ValueError("Choose a photo first.")
    with transaction() as data:
        row = find(data[table], row_id)
        if row is None:
            raise ValueError("That item no longer exists.")
        row["photo"] = photo


# ---------------------------------------------------------------- places & landmarks

def list_places():
    # Places first, then landmarks; each group A-Z (same order as before).
    places = sorted(load_data()["places"], key=lambda p: p["name"].casefold())
    return sorted(places, key=lambda p: p["kind"] != "Place")


def add_place(name, kind, photo=None):
    if kind not in PLACE_KINDS:
        raise ValueError("Kind must be Place or Landmark.")
    name = required(name, "Name")
    with transaction() as data:
        check_unique_place(data, name)
        place = {"id": new_id(data, "places"), "name": name, "kind": kind, "photo": photo}
        data["places"].append(place)
        return place["id"]


def delete_place(place_id):
    """Also deletes the restaurants (and their menus) at this place."""
    with transaction() as data:
        gone = {r["id"] for r in data["restaurants"] if r["place_id"] == place_id}
        data["places"] = [p for p in data["places"] if p["id"] != place_id]
        data["restaurants"] = [r for r in data["restaurants"] if r["id"] not in gone]
        data["menu_items"] = [m for m in data["menu_items"] if m["restaurant_id"] not in gone]


# ---------------------------------------------------------------- restaurants

def list_restaurants(place_id=None):
    data = load_data()
    places = {p["id"]: p["name"] for p in data["places"]}
    rows = [dict(r, place=places.get(r["place_id"], "")) for r in data["restaurants"]
            if place_id is None or r["place_id"] == place_id]
    return sorted(rows, key=lambda r: r["name"].casefold())


def add_restaurant(name, place_id, photo=None):
    name = required(name, "Name")
    with transaction() as data:
        if find(data["places"], place_id) is None:
            raise ValueError("Choose a location that exists.")
        restaurant = {"id": new_id(data, "restaurants"), "name": name,
                      "place_id": place_id, "photo": photo}
        data["restaurants"].append(restaurant)
        return restaurant["id"]


def delete_restaurant(restaurant_id):
    """Also deletes this restaurant's menu."""
    with transaction() as data:
        data["restaurants"] = [r for r in data["restaurants"] if r["id"] != restaurant_id]
        data["menu_items"] = [m for m in data["menu_items"] if m["restaurant_id"] != restaurant_id]


# ---------------------------------------------------------------- menu items

def list_menu(restaurant_id):
    items = [m for m in load_data()["menu_items"] if m["restaurant_id"] == restaurant_id]
    return sorted(items, key=lambda m: m["name"].casefold())


def add_menu_item(restaurant_id, name, price, photo=None):
    name = required(name, "Name")
    price = valid_price(price)
    with transaction() as data:
        if find(data["restaurants"], restaurant_id) is None:
            raise ValueError("Choose a restaurant that exists.")
        item = {"id": new_id(data, "menu_items"), "restaurant_id": restaurant_id,
                "name": name, "price": price, "photo": photo}
        data["menu_items"].append(item)
        return item["id"]


def update_menu_item(item_id, name, price, photo=None):
    """Change name and price. The photo only changes if a new one is given."""
    name = required(name, "Name")
    price = valid_price(price)
    with transaction() as data:
        item = find(data["menu_items"], item_id)
        if item is None:
            raise ValueError("That menu item no longer exists.")
        item["name"], item["price"] = name, price
        if photo:
            item["photo"] = photo


def delete_menu_item(item_id):
    with transaction() as data:
        data["menu_items"] = [m for m in data["menu_items"] if m["id"] != item_id]


# ---------------------------------------------------------------- cart, billing, orders

def cart_lines(cart):
    """Turn a cart {menu_item_id: qty} into full lines using CURRENT prices.

    Items the admin deleted in the meantime simply drop out.
    """
    if not cart:
        return []
    data = load_data()
    restaurants = {r["id"]: r["name"] for r in data["restaurants"]}
    lines = []
    for item in data["menu_items"]:
        qty = cart.get(item["id"], 0)
        if qty > 0 and item["restaurant_id"] in restaurants:
            lines.append({"id": item["id"], "name": item["name"], "price": item["price"],
                          "photo": item["photo"], "restaurant": restaurants[item["restaurant_id"]],
                          "qty": qty})
    return sorted(lines, key=lambda line: line["id"])


def compute_bill(lines):
    """The billing summary for a list of lines that each have 'price' and 'qty'."""
    subtotal = round(sum(line["price"] * line["qty"] for line in lines), 2)
    delivery_fee = DELIVERY_FEE if subtotal > 0 else 0.0
    tax = round(subtotal * TAX_RATE, 2)
    total = round(subtotal + delivery_fee + tax, 2)
    return {"subtotal": subtotal, "delivery_fee": delivery_fee, "tax": tax, "total": total}


def place_order(customer, address, cart):
    """Save the order with its bill. Returns the new order id."""
    customer = required(customer, "Your name")
    address = required(address, "Delivery address")
    lines = cart_lines(cart)
    if not lines:
        raise ValueError("Your cart is empty.")
    bill = compute_bill(lines)
    with transaction() as data:
        order = {"id": new_id(data, "orders"), "customer": customer, "address": address,
                 "restaurant": lines[0]["restaurant"], **bill,
                 "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "items": [{"name": l["name"], "price": l["price"], "qty": l["qty"]} for l in lines]}
        data["orders"].append(order)
        return order["id"]


def get_order(order_id):
    order = find(load_data()["orders"], order_id)
    if order is None:
        raise ValueError("Order not found.")
    return order


def list_orders():
    return sorted(load_data()["orders"], key=lambda o: o["id"], reverse=True)


# ================================================================ text-menu version
# Run with:  python backend.py
# Everything below only talks to the functions above, just like the web front-end.

LINE = "=" * 44


def money(amount):
    return f"{CURRENCY}{amount:,.2f}"


# ---- input helpers: every one keeps asking until the answer is valid

def ask_text(prompt):
    while True:
        text = input(prompt).strip()
        if text:
            return text
        print("  Please type something.")


def ask_int(prompt, low, high):
    """Ask for a whole number from low to high."""
    while True:
        text = input(prompt).strip()
        try:
            number = int(text)
        except ValueError:
            print(f"  '{text}' is not a number. Enter a whole number from {low} to {high}.")
            continue
        if low <= number <= high:
            return number
        print(f"  Please enter a number from {low} to {high}.")


def ask_price(prompt):
    while True:
        try:
            return valid_price(input(prompt))
        except ValueError as error:
            print(f"  {error}")


def ask_yes_no(prompt):
    while True:
        answer = input(prompt + " (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please answer y or n.")


def show_menu(title, options):
    """Print a numbered menu and return the chosen number (0 is always Back/Exit)."""
    print(f"\n{LINE}\n  {title}\n{LINE}")
    for number, label in options:
        print(f"  {number}. {label}")
    return ask_int("Choose an option: ", 0, max(n for n, _ in options))


def pick(rows, label, empty_message):
    """Let the user choose one row from a list. Returns the row, or None for 'back'."""
    if not rows:
        print(f"  {empty_message}")
        return None
    print()
    for number, row in enumerate(rows, 1):
        print(f"  {number}. {label(row)}")
    print("  0. Back")
    choice = ask_int("Choose a number: ", 0, len(rows))
    return rows[choice - 1] if choice else None


def run(action, *args):
    """Run an action and show any validation error instead of crashing."""
    try:
        return action(*args)
    except ValueError as error:
        print(f"  Error: {error}")


# ---- displaying results

def place_label(place):
    return f"{place['name']} ({place['kind']})"


def print_menu_list(items):
    for number, item in enumerate(items, 1):
        print(f"  {number}. {item['name']:<24}{money(item['price']):>10}")


def print_bill(bill, lines=()):
    for line in lines:
        print(f"  {line['qty']} x {line['name']:<24}{money(line['price'] * line['qty']):>10}")
    if lines:
        print("  " + "-" * 40)
    print(f"  {'Subtotal':<30}{money(bill['subtotal']):>10}")
    print(f"  {'Delivery':<30}{money(bill['delivery_fee']):>10}")
    print(f"  {f'Tax ({TAX_RATE:.0%})':<30}{money(bill['tax']):>10}")
    print(f"  {'TOTAL':<30}{money(bill['total']):>10}")


def print_receipt(order):
    print(f"\n{LINE}\n  Order #{order['id']} - {order['restaurant']}\n{LINE}")
    print(f"  {order['created_at']}  |  {order['customer']}")
    print(f"  Deliver to: {order['address']}\n")
    print_bill(order, order["items"])


# ---- customer operations

def browse_menus():
    """Operation 1: look at restaurants and their menus."""
    place = pick(list_places(), place_label, "No locations yet. Ask the admin to add some.")
    if place is None:
        return
    restaurant = pick(list_restaurants(place["id"]), lambda r: r["name"],
                      f"No restaurants near {place['name']} yet.")
    if restaurant is None:
        return
    print(f"\n  Menu - {restaurant['name']}\n  " + "-" * 40)
    menu = list_menu(restaurant["id"])
    print_menu_list(menu) if menu else print("  This restaurant has no menu items yet.")


def show_cart(cart):
    lines = cart_lines(cart)
    if not lines:
        print("  Your cart is empty.")
        return
    print()
    print_bill(compute_bill(lines), lines)


def checkout(cart, place):
    """Ask for delivery details and save the order. Returns True when the order was placed."""
    if not cart_lines(cart):
        print("  Your cart is empty.")
        return False
    show_cart(cart)
    name = ask_text("\nYour name: ")
    street = ask_text("Street / building / unit: ")
    order_id = run(place_order, name, f"{street}, near {place['name']}", cart)
    if order_id is None:
        return False
    print("\n  Order placed! Your food is on the way.")
    print_receipt(get_order(order_id))
    return True


def order_food():
    """Operation 2: choose a restaurant, fill a cart and check out."""
    place = pick(list_places(), place_label, "No locations yet. Ask the admin to add some.")
    if place is None:
        return
    restaurant = pick(list_restaurants(place["id"]), lambda r: r["name"],
                      f"No restaurants near {place['name']} yet.")
    if restaurant is None:
        return
    menu = list_menu(restaurant["id"])
    if not menu:
        print("  This restaurant has no menu items yet.")
        return

    cart = {}   # {menu_item_id: quantity}
    while True:
        choice = show_menu(f"Ordering from {restaurant['name']}",
                           [(1, "Add an item"), (2, "Remove an item"), (3, "View cart"),
                            (4, "Checkout"), (0, "Cancel order")])
        if choice == 0:
            return
        if choice == 1:
            print()
            print_menu_list(menu)
            item = menu[ask_int("Item number: ", 1, len(menu)) - 1]
            cart[item["id"]] = cart.get(item["id"], 0) + ask_int("How many (1-99): ", 1, 99)
            print(f"  Added {item['name']}.")
        elif choice == 2:
            lines = cart_lines(cart)
            line = pick(lines, lambda l: f"{l['qty']} x {l['name']}", "Your cart is empty.")
            if line:
                del cart[line["id"]]
                print(f"  Removed {line['name']}.")
        elif choice == 3:
            show_cart(cart)
        elif choice == 4 and checkout(cart, place):
            return


def view_orders():
    """Operation 3: look up past orders."""
    orders = list_orders()
    order = pick(orders, lambda o: f"#{o['id']}  {o['customer']:<12} {o['restaurant']:<14}"
                                   f"{money(o['total']):>10}  {o['created_at']}", "No orders yet.")
    if order:
        print_receipt(order)


# ---- admin operations

def admin_login():
    password = os.environ.get("ADMIN_PASSWORD", "admin123")
    for attempt in range(3):
        if hmac.compare_digest(input("Admin password: ").encode(), password.encode()):
            return True
        print("  Wrong password.")
    return False


def admin_places():
    while True:
        choice = show_menu("Places & Landmarks", [(1, "List"), (2, "Add"), (3, "Delete"), (0, "Back")])
        if choice == 0:
            return
        if choice == 1:
            for place in list_places():
                print(f"  - {place_label(place)}")
        elif choice == 2:
            name = ask_text("Name: ")
            kind = PLACE_KINDS[ask_int("Type (1 = Place, 2 = Landmark): ", 1, 2) - 1]
            if run(add_place, name, kind) is not None:
                print(f"  Added {name}.")
        else:
            place = pick(list_places(), place_label, "Nothing to delete.")
            if place and ask_yes_no(f"Delete {place['name']} and all its restaurants and menus?"):
                delete_place(place["id"])
                print("  Deleted.")


def admin_restaurants():
    while True:
        choice = show_menu("Restaurants", [(1, "List"), (2, "Add"), (3, "Delete"), (0, "Back")])
        if choice == 0:
            return
        if choice == 1:
            for r in list_restaurants():
                print(f"  - {r['name']} ({r['place']})")
        elif choice == 2:
            place = pick(list_places(), place_label, "Add a place or landmark first.")
            if place:
                name = ask_text("Restaurant name: ")
                if run(add_restaurant, name, place["id"]) is not None:
                    print(f"  Added {name}.")
        else:
            restaurant = pick(list_restaurants(), lambda r: f"{r['name']} ({r['place']})", "Nothing to delete.")
            if restaurant and ask_yes_no(f"Delete {restaurant['name']} and its menu?"):
                delete_restaurant(restaurant["id"])
                print("  Deleted.")


def admin_menus():
    restaurant = pick(list_restaurants(), lambda r: f"{r['name']} ({r['place']})",
                      "Add a restaurant first.")
    if restaurant is None:
        return
    while True:
        choice = show_menu(f"Menu - {restaurant['name']}",
                           [(1, "List"), (2, "Add item"), (3, "Edit item"), (4, "Delete item"), (0, "Back")])
        menu = list_menu(restaurant["id"])
        if choice == 0:
            return
        if choice == 1:
            print_menu_list(menu) if menu else print("  No menu items yet.")
        elif choice == 2:
            name = ask_text("Food name: ")
            if run(add_menu_item, restaurant["id"], name, ask_price("Price: ")) is not None:
                print(f"  Added {name}.")
        else:
            item = pick(menu, lambda m: f"{m['name']} - {money(m['price'])}", "No menu items yet.")
            if item is None:
                continue
            if choice == 3:
                name = ask_text(f"New name [{item['name']}]: ")
                try:
                    update_menu_item(item["id"], name, ask_price("New price: "))
                    print("  Updated.")
                except ValueError as error:
                    print(f"  Error: {error}")
            elif ask_yes_no(f"Delete {item['name']}?"):
                delete_menu_item(item["id"])
                print("  Deleted.")


def admin_sales():
    orders = list_orders()
    print(f"\n  Orders: {len(orders)}    Revenue: {money(sum(o['total'] for o in orders))}")


def admin_menu():
    """Operation 4: password-protected management area."""
    if not admin_login():
        print("  Too many wrong attempts.")
        return
    actions = {1: admin_places, 2: admin_restaurants, 3: admin_menus, 4: admin_sales}
    while True:
        choice = show_menu("Admin", [(1, "Places & Landmarks"), (2, "Restaurants"), (3, "Menus"),
                                     (4, "Orders & Revenue"), (0, "Log out")])
        if choice == 0:
            return
        actions[choice]()


def self_check():
    """Operation 5: quick test of the billing math."""
    bill = compute_bill([{"price": 100, "qty": 2}, {"price": 50.5, "qty": 1}])
    assert bill == {"subtotal": 250.5, "delivery_fee": 49.0, "tax": 30.06, "total": 329.56}, bill
    assert compute_bill([])["total"] == 0
    print("  Billing math OK:", bill)


def main():
    """The main menu. It repeats until the user chooses Exit."""
    init_db()
    actions = {1: browse_menus, 2: order_food, 3: view_orders, 4: admin_menu, 5: self_check}
    print(f"\n{LINE}\n  Welcome to QuickBite\n{LINE}")
    while True:
        choice = show_menu("MAIN MENU", [(1, "Browse restaurants & menus"), (2, "Order food"),
                                         (3, "View past orders"), (4, "Admin"),
                                         (5, "Run billing self-check"), (0, "Exit")])
        if choice == 0:
            print("\n  Thank you for using QuickBite. Goodbye!")
            return
        actions[choice]()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n\n  Goodbye!")
