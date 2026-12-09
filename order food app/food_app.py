"""
food_app.py - QuickBite Food Ordering System (console version)

A menu-driven program where customers can browse restaurants, order food and
view receipts, and an admin can manage places, restaurants and menus.

Only Python's built-in modules are used (json, math, os, datetime).
No database and no installs are needed.  Run it with:   python food_app.py

Data is saved in food_app.json (next to this file) so it is still there
the next time the program runs.

The same functions are also used by frontend.py (the window version), so all
the rules (validation, billing, saving) live here in ONE place.
"""
import json
import math
import os
from datetime import datetime

# ---------------------------------------------------------------- settings (variables)

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "food_app.json")
CURRENCY = "PHP"
DELIVERY_FEE = 49.00
TAX_RATE = 0.12            # 12% tax
ADMIN_PASSWORD = "admin123"
PLACE_KINDS = ["Place", "Landmark"]
LINE = "=" * 44

MAX_NAME_LENGTH = 30       # restaurants, places, food names, customer names
MAX_ADDRESS_LENGTH = 100   # the full delivery address
MAX_PRICE = 100000         # no menu item may cost more than this
MAX_QUANTITY = 99          # most of one item allowed in a cart
NAME_WIDTH = 22            # how wide a name column is when printed


# ---------------------------------------------------------------- saving and loading data
# All data is kept in ONE dictionary with these lists inside it:
#   places, restaurants, menu_items, orders
# Each order stores its own copy of the item names and prices, so changing
# a menu later never changes an old receipt.

# The keys every row must have. Used to check the file when it is loaded.
REQUIRED_KEYS = {
    "places": ["id", "name", "kind"],
    "restaurants": ["id", "name", "place_id"],
    "menu_items": ["id", "restaurant_id", "name", "price"],
    "orders": ["id", "customer", "address", "restaurant", "subtotal",
               "delivery_fee", "tax", "total", "created_at", "items"],
}


def new_data():
    """Return an empty data dictionary."""
    return {
        "next_id": {"places": 1, "restaurants": 1, "menu_items": 1, "orders": 1},
        "places": [],
        "restaurants": [],
        "menu_items": [],
        "orders": [],
    }


def next_id(data, table):
    """Give out the next free id number for a table (places, restaurants...)."""
    number = data["next_id"][table]
    data["next_id"][table] = number + 1
    return number


def save_data(data):
    """Write the data dictionary to the JSON file.

    It writes to a temporary file first and then swaps it in. That way, if the
    program is closed in the middle of saving, the old file is still fine.
    Raises OSError if the file cannot be written (disk full, no permission...).
    """
    temp_file = DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    os.replace(temp_file, DATA_FILE)


def check_data(data):
    """Check that loaded data has the right shape and tidy up small problems.

    Returns the data, or None if the file cannot be used safely.
    """
    if not isinstance(data, dict):
        return None
    empty = new_data()

    # every table must exist and must be a list of dictionaries with the right keys
    for table in REQUIRED_KEYS:
        rows = data.setdefault(table, [])
        if not isinstance(rows, list):
            return None
        for row in rows:
            if not isinstance(row, dict):
                return None
            for key in REQUIRED_KEYS[table]:
                if key not in row:
                    return None

    # the id counters must be ahead of every id already used
    if not isinstance(data.get("next_id"), dict):
        data["next_id"] = {}
    for table in empty["next_id"]:
        highest = 0
        for row in data[table]:
            if isinstance(row["id"], int) and row["id"] > highest:
                highest = row["id"]
        counter = data["next_id"].get(table, 1)
        if not isinstance(counter, int) or counter <= highest:
            counter = highest + 1
        data["next_id"][table] = counter

    # remove restaurants/menu items whose parent no longer exists (hand-edited file)
    place_ids = [place["id"] for place in data["places"]]
    data["restaurants"] = [r for r in data["restaurants"] if r["place_id"] in place_ids]
    restaurant_ids = [r["id"] for r in data["restaurants"]]
    data["menu_items"] = [m for m in data["menu_items"] if m["restaurant_id"] in restaurant_ids]
    return data


def load_data():
    """Read the JSON file. On the very first run, create it with sample data.

    Returns the data, or None (after printing a message) if the file is unusable.
    """
    if not os.path.exists(DATA_FILE):
        data = new_data()
        add_sample_data(data)
        try:
            save_data(data)
        except OSError:
            print("Note: could not create food_app.json, so nothing will be saved.")
        return data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = check_data(json.load(file))
    except (OSError, ValueError):          # ValueError also covers bad JSON
        data = None
    if data is None:
        print("The data file could not be read. Fix or rename food_app.json and try again.")
    return data


def add_sample_data(data):
    """Starter data so the menu is not empty the first time."""
    city = add_place(data, "City Center", "Place")
    tower = add_place(data, "Clock Tower", "Landmark")
    burger = add_restaurant(data, "Burger Barn", city)
    noodle = add_restaurant(data, "Noodle House", tower)
    add_menu_item(data, burger, "Classic Burger", 120)
    add_menu_item(data, burger, "Fries", 60)
    add_menu_item(data, burger, "Iced Tea", 45)
    add_menu_item(data, noodle, "Beef Noodle Soup", 150)
    add_menu_item(data, noodle, "Dumplings (6 pcs)", 90)


# ---------------------------------------------------------------- input validation
# The "get_" functions keep asking until the user types something valid.
# The "clean_" and "parse_" functions raise ValueError with a clear message.

def clean_text(text, label, max_length=MAX_NAME_LENGTH):
    """Trim the text and check it. Returns the cleaned text or raises ValueError."""
    if text is None:
        text = ""
    text = " ".join(str(text).split())      # trims and squeezes extra spaces/new lines
    if text == "":
        raise ValueError(f"{label} is required.")
    if len(text) > max_length:
        raise ValueError(f"{label} must be {max_length} characters or fewer.")
    return text


def parse_price(text):
    """Turn text into a price. Raises ValueError with a clear message if it is not valid."""
    try:
        price = float(str(text).strip())
    except ValueError:
        raise ValueError("Price must be a number, like 75 or 49.50.")
    if not math.isfinite(price):
        raise ValueError("Price must be a real number.")
    if price <= 0:
        raise ValueError("Price must be more than 0.")
    if price > MAX_PRICE:
        raise ValueError(f"Price cannot be more than {money(MAX_PRICE)}.")
    return round(price, 2)


def get_text(prompt, max_length=MAX_NAME_LENGTH):
    """Ask for text that is not empty and not too long."""
    while True:
        try:
            return clean_text(input(prompt), "This entry", max_length)
        except ValueError as error:
            print("  " + str(error))


def get_int(prompt, low, high):
    """Ask for a whole number from low to high."""
    while True:
        text = input(prompt).strip()
        try:
            number = int(text)
        except ValueError:
            print(f"  '{text}' is not a number. Enter a whole number from {low} to {high}.")
            continue
        if number >= low and number <= high:
            return number
        print(f"  Please enter a number from {low} to {high}.")


def get_price(prompt):
    """Ask for a price until the user types a valid one."""
    while True:
        try:
            return parse_price(input(prompt))
        except ValueError as error:
            print("  " + str(error))


def get_yes_no(prompt):
    """Ask a yes/no question. Returns True for yes, False for no."""
    while True:
        answer = input(prompt + " (y/n): ").strip().lower()
        if answer == "y" or answer == "yes":
            return True
        if answer == "n" or answer == "no":
            return False
        print("  Please answer y or n.")


# ---------------------------------------------------------------- finding and changing data

def money(amount):
    return f"{CURRENCY} {amount:,.2f}"


def short(text, width):
    """Cut long text so tables stay lined up."""
    if len(text) <= width:
        return text
    return text[:width - 3] + "..."


def find_by_id(rows, row_id):
    """Return the row (dictionary) with this id, or None if there is none."""
    for row in rows:
        if row["id"] == row_id:
            return row
    return None


def restaurants_at(data, place_id):
    """All restaurants located at one place."""
    found = []
    for restaurant in data["restaurants"]:
        if restaurant["place_id"] == place_id:
            found.append(restaurant)
    return found


def menu_of(data, restaurant_id):
    """All menu items of one restaurant."""
    found = []
    for item in data["menu_items"]:
        if item["restaurant_id"] == restaurant_id:
            found.append(item)
    return found


def name_taken(rows, name):
    """True if a row in the list already has this name (capital letters don't matter)."""
    for row in rows:
        if row["name"].lower() == name.lower():
            return True
    return False


def place_name_exists(data, name):
    return name_taken(data["places"], name)


def add_place(data, name, kind):
    """Add a place or landmark. Returns its id. Raises ValueError if the input is bad."""
    name = clean_text(name, "Name")
    if kind not in PLACE_KINDS:
        raise ValueError("Type must be Place or Landmark.")
    if place_name_exists(data, name):
        raise ValueError("That name already exists.")
    place = {"id": next_id(data, "places"), "name": name, "kind": kind, "photo": None}
    data["places"].append(place)
    return place["id"]


def add_restaurant(data, name, place_id):
    """Add a restaurant at a place. Returns its id. Raises ValueError if the input is bad."""
    name = clean_text(name, "Name")
    if find_by_id(data["places"], place_id) is None:
        raise ValueError("Choose a location that exists.")
    if name_taken(restaurants_at(data, place_id), name):
        raise ValueError("That restaurant is already listed at this location.")
    restaurant = {"id": next_id(data, "restaurants"), "name": name,
                  "place_id": place_id, "photo": None}
    data["restaurants"].append(restaurant)
    return restaurant["id"]


def add_menu_item(data, restaurant_id, name, price):
    """Add a food item to a menu. Returns its id. Raises ValueError if the input is bad."""
    name = clean_text(name, "Name")
    price = parse_price(price)
    if find_by_id(data["restaurants"], restaurant_id) is None:
        raise ValueError("Choose a restaurant that exists.")
    if name_taken(menu_of(data, restaurant_id), name):
        raise ValueError("That item is already on this menu.")
    item = {"id": next_id(data, "menu_items"), "restaurant_id": restaurant_id,
            "name": name, "price": price, "photo": None}
    data["menu_items"].append(item)
    return item["id"]


def update_menu_item(data, item_id, name, price):
    """Change the name and price of a menu item. Raises ValueError if the input is bad."""
    item = find_by_id(data["menu_items"], item_id)
    if item is None:
        raise ValueError("That menu item no longer exists.")
    name = clean_text(name, "Name")
    price = parse_price(price)
    others = [m for m in menu_of(data, item["restaurant_id"]) if m["id"] != item_id]
    if name_taken(others, name):
        raise ValueError("Another item on this menu already has that name.")
    item["name"] = name
    item["price"] = price


def delete_menu_item(data, item_id):
    item = find_by_id(data["menu_items"], item_id)
    if item is not None:
        data["menu_items"].remove(item)


def delete_place(data, place_id):
    """Delete a place together with its restaurants and their menus."""
    for restaurant in restaurants_at(data, place_id):
        delete_restaurant(data, restaurant["id"])
    place = find_by_id(data["places"], place_id)
    if place is not None:
        data["places"].remove(place)


def delete_restaurant(data, restaurant_id):
    """Delete a restaurant together with its menu."""
    for item in menu_of(data, restaurant_id):
        data["menu_items"].remove(item)
    restaurant = find_by_id(data["restaurants"], restaurant_id)
    if restaurant is not None:
        data["restaurants"].remove(restaurant)


def place_label(place):
    return f"{place['name']} ({place['kind']})"


def restaurant_label(data, restaurant):
    place = find_by_id(data["places"], restaurant["place_id"])
    if place is None:
        return restaurant["name"]
    return f"{restaurant['name']} ({place['name']})"


# ---------------------------------------------------------------- billing

def compute_bill(lines):
    """Calculate the bill for a list of lines. Each line has a price and a qty."""
    subtotal = 0
    for line in lines:
        subtotal = subtotal + line["price"] * line["qty"]
    subtotal = round(subtotal, 2)
    if subtotal > 0:
        delivery_fee = DELIVERY_FEE
    else:
        delivery_fee = 0.0
    tax = round(subtotal * TAX_RATE, 2)
    total = round(subtotal + delivery_fee + tax, 2)
    return {"subtotal": subtotal, "delivery_fee": delivery_fee, "tax": tax, "total": total}


def cart_to_lines(data, cart):
    """Turn the cart {item_id: quantity} into lines with name, price and quantity.

    Items the admin deleted in the meantime, and empty quantities, are skipped.
    """
    lines = []
    for item_id in cart:
        item = find_by_id(data["menu_items"], item_id)
        if item is not None and cart[item_id] > 0:
            lines.append({"id": item_id, "name": item["name"],
                          "price": item["price"], "qty": cart[item_id]})
    return lines


def create_order(data, customer, address, restaurant_name, lines):
    """Build the order, add it to the data and save the file. Returns the order.

    Raises ValueError for bad input, and OSError if the order could not be saved
    (in that case the order is NOT kept, so the data stays correct).
    """
    customer = clean_text(customer, "Your name")
    address = clean_text(address, "Delivery address", MAX_ADDRESS_LENGTH)
    if len(lines) == 0:
        raise ValueError("Your cart is empty.")
    bill = compute_bill(lines)
    order = {
        "id": next_id(data, "orders"),
        "customer": customer,
        "address": address,
        "restaurant": restaurant_name,
        "subtotal": bill["subtotal"],
        "delivery_fee": bill["delivery_fee"],
        "tax": bill["tax"],
        "total": bill["total"],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "items": [],
    }
    for line in lines:
        order["items"].append({"name": line["name"], "price": line["price"], "qty": line["qty"]})
    data["orders"].append(order)
    try:
        save_data(data)
    except OSError:
        data["orders"].remove(order)             # undo, then tell the caller
        data["next_id"]["orders"] = order["id"]
        raise
    return order


def save_changes(data):
    """Save after an admin change. Prints a warning if saving fails. Returns True/False."""
    try:
        save_data(data)
        return True
    except OSError:
        print("  Warning: the change could not be saved to food_app.json.")
        return False


# ---------------------------------------------------------------- displaying results

def show_menu(title, options, zero_label):
    """Print a numbered menu and return the number the user chose (0 = back/exit)."""
    print("\n" + LINE)
    print("  " + title)
    print(LINE)
    for i in range(len(options)):
        print(f"  {i + 1}. {options[i]}")
    print(f"  0. {zero_label}")
    return get_int("Choose an option: ", 0, len(options))


def pick_from(names, empty_message):
    """Show a numbered list and let the user choose one.

    Returns the position in the list (0, 1, 2...) or -1 if the user chose Back
    or the list was empty.
    """
    if len(names) == 0:
        print("  " + empty_message)
        return -1
    print()
    for i in range(len(names)):
        print(f"  {i + 1}. {names[i]}")
    print("  0. Back")
    return get_int("Choose a number: ", 0, len(names)) - 1


def show_menu_items(items):
    for i in range(len(items)):
        name = short(items[i]["name"], NAME_WIDTH)
        print(f"  {i + 1}. {name:<{NAME_WIDTH}}{money(items[i]['price']):>14}")


def show_bill(bill, lines):
    for line in lines:
        name = short(line["name"], NAME_WIDTH)
        print(f"  {line['qty']} x {name:<{NAME_WIDTH}}{money(line['price'] * line['qty']):>14}")
    if len(lines) > 0:
        print("  " + "-" * 40)
    tax_label = "Tax (" + str(round(TAX_RATE * 100)) + "%)"
    print(f"  {'Subtotal':<28}{money(bill['subtotal']):>14}")
    print(f"  {'Delivery':<28}{money(bill['delivery_fee']):>14}")
    print(f"  {tax_label:<28}{money(bill['tax']):>14}")
    print(f"  {'TOTAL':<28}{money(bill['total']):>14}")


def show_receipt(order):
    print("\n" + LINE)
    print(f"  Order #{order['id']} - {order['restaurant']}")
    print(LINE)
    print(f"  {order['created_at']}  |  {order['customer']}")
    print(f"  Deliver to: {order['address']}\n")
    show_bill(order, order["items"])


# ---------------------------------------------------------------- operation 1: browse

def choose_restaurant(data):
    """Let the user pick a place and then a restaurant. Returns (place, restaurant) or None."""
    names = []
    for place in data["places"]:
        names.append(place_label(place))
    choice = pick_from(names, "No locations yet. Ask the admin to add some.")
    if choice == -1:
        return None
    place = data["places"][choice]

    restaurants = restaurants_at(data, place["id"])
    names = []
    for restaurant in restaurants:
        names.append(restaurant["name"])
    choice = pick_from(names, f"No restaurants near {place['name']} yet.")
    if choice == -1:
        return None
    return place, restaurants[choice]


def browse_menus(data):
    """Show the menu of the restaurant the user picks."""
    picked = choose_restaurant(data)
    if picked is None:
        return
    restaurant = picked[1]
    items = menu_of(data, restaurant["id"])
    print(f"\n  Menu - {restaurant['name']}")
    print("  " + "-" * 40)
    if len(items) == 0:
        print("  This restaurant has no menu items yet.")
    else:
        show_menu_items(items)


# ---------------------------------------------------------------- operation 2: order

def checkout(data, place, restaurant, cart):
    """Ask for delivery details, save the order. Returns True if the order was placed."""
    lines = cart_to_lines(data, cart)
    if len(lines) == 0:
        print("  Your cart is empty.")
        return False
    print()
    show_bill(compute_bill(lines), lines)
    customer = get_text("\nYour name: ")
    street = get_text("Street / building / unit: ", 60)
    try:
        order = create_order(data, customer, f"{street}, near {place['name']}",
                             restaurant["name"], lines)
    except ValueError as error:
        print("  " + str(error))
        return False
    except OSError:
        print("  Sorry, your order could not be saved. Please try again.")
        return False

    print("\n  Order placed! Your food is on the way.")
    show_receipt(order)
    return True


def add_to_cart(cart, items):
    """Ask which item and how many, then put it in the cart (max 99 of each)."""
    print()
    show_menu_items(items)
    number = get_int("Item number: ", 1, len(items))
    item = items[number - 1]
    already = cart.get(item["id"], 0)
    room = MAX_QUANTITY - already
    if room == 0:
        print(f"  You already have {MAX_QUANTITY} x {item['name']}, the most allowed.")
        return
    quantity = get_int(f"How many (1-{room}): ", 1, room)
    cart[item["id"]] = already + quantity
    print(f"  Added {quantity} x {item['name']}.")


def order_food(data):
    """Pick a restaurant, fill a cart, then check out."""
    picked = choose_restaurant(data)
    if picked is None:
        return
    place, restaurant = picked
    items = menu_of(data, restaurant["id"])
    if len(items) == 0:
        print("  This restaurant has no menu items yet.")
        return

    cart = {}        # {item_id: quantity}
    ordering = True
    while ordering:
        choice = show_menu("Ordering from " + restaurant["name"],
                           ["Add an item", "Remove an item", "View cart", "Checkout"],
                           "Cancel order")
        if choice == 0:
            ordering = False
        elif choice == 1:
            add_to_cart(cart, items)
        elif choice == 2:
            lines = cart_to_lines(data, cart)
            names = []
            for line in lines:
                names.append(f"{line['qty']} x {line['name']}")
            position = pick_from(names, "Your cart is empty.")
            if position != -1:
                del cart[lines[position]["id"]]
                print("  Removed.")
        elif choice == 3:
            lines = cart_to_lines(data, cart)
            if len(lines) == 0:
                print("  Your cart is empty.")
            else:
                print()
                show_bill(compute_bill(lines), lines)
        elif choice == 4:
            if checkout(data, place, restaurant, cart):
                ordering = False


# ---------------------------------------------------------------- operation 3: past orders

def view_orders(data):
    """List past orders (newest first) and show the receipt of the one chosen."""
    orders = data["orders"][::-1]
    names = []
    for order in orders:
        names.append(f"#{order['id']}  {short(order['customer'], 12):<12}  "
                     f"{short(order['restaurant'], 14):<14}"
                     f"{money(order['total']):>14}  {order['created_at']}")
    position = pick_from(names, "No orders yet.")
    if position != -1:
        show_receipt(orders[position])


# ---------------------------------------------------------------- operation 4: admin

def admin_login():
    """Allow 3 tries for the password."""
    for attempt in range(3):
        if input("Admin password: ") == ADMIN_PASSWORD:
            return True
        print(f"  Wrong password. ({2 - attempt} tries left)")
    return False


def manage_places(data):
    running = True
    while running:
        choice = show_menu("Places & Landmarks", ["List", "Add", "Delete"], "Back")
        if choice == 0:
            running = False
        elif choice == 1:
            if len(data["places"]) == 0:
                print("  No places yet.")
            for place in data["places"]:
                print(f"  - {place_label(place)}")
        elif choice == 2:
            name = get_text("Name: ")
            kind = PLACE_KINDS[get_int("Type (1 = Place, 2 = Landmark): ", 1, 2) - 1]
            try:
                add_place(data, name, kind)
            except ValueError as error:
                print("  " + str(error))
            else:
                save_changes(data)
                print(f"  Added {name}.")
        elif choice == 3:
            names = []
            for place in data["places"]:
                names.append(place_label(place))
            position = pick_from(names, "Nothing to delete.")
            if position != -1:
                place = data["places"][position]
                if get_yes_no(f"Delete {place['name']} and all its restaurants and menus?"):
                    delete_place(data, place["id"])
                    save_changes(data)
                    print("  Deleted.")


def pick_any_restaurant(data):
    """Pick from ALL restaurants. Returns the restaurant or None."""
    names = []
    for restaurant in data["restaurants"]:
        names.append(restaurant_label(data, restaurant))
    position = pick_from(names, "Add a restaurant first.")
    if position == -1:
        return None
    return data["restaurants"][position]


def manage_restaurants(data):
    running = True
    while running:
        choice = show_menu("Restaurants", ["List", "Add", "Delete"], "Back")
        if choice == 0:
            running = False
        elif choice == 1:
            if len(data["restaurants"]) == 0:
                print("  No restaurants yet.")
            for restaurant in data["restaurants"]:
                print(f"  - {restaurant_label(data, restaurant)}")
        elif choice == 2:
            names = []
            for place in data["places"]:
                names.append(place_label(place))
            position = pick_from(names, "Add a place or landmark first.")
            if position != -1:
                name = get_text("Restaurant name: ")
                try:
                    add_restaurant(data, name, data["places"][position]["id"])
                except ValueError as error:
                    print("  " + str(error))
                else:
                    save_changes(data)
                    print(f"  Added {name}.")
        elif choice == 3:
            restaurant = pick_any_restaurant(data)
            if restaurant is not None and get_yes_no(f"Delete {restaurant['name']} and its menu?"):
                delete_restaurant(data, restaurant["id"])
                save_changes(data)
                print("  Deleted.")


def edit_menu_item(data, item):
    """Ask for a new name and price (Enter keeps the old one) and update the item."""
    new_name = input(f"New name (Enter to keep '{item['name']}'): ").strip()
    if new_name == "":
        new_name = item["name"]
    new_price = input(f"New price (Enter to keep {money(item['price'])}): ").strip()
    if new_price == "":
        new_price = item["price"]
    try:
        update_menu_item(data, item["id"], new_name, new_price)
    except ValueError as error:
        print("  " + str(error))
    else:
        save_changes(data)
        print("  Updated.")


def manage_menus(data):
    restaurant = pick_any_restaurant(data)
    if restaurant is None:
        return
    running = True
    while running:
        choice = show_menu("Menu - " + restaurant["name"],
                           ["List", "Add item", "Edit item", "Delete item"], "Back")
        items = menu_of(data, restaurant["id"])
        if choice == 0:
            running = False
        elif choice == 1:
            if len(items) == 0:
                print("  No menu items yet.")
            else:
                show_menu_items(items)
        elif choice == 2:
            name = get_text("Food name: ")
            price = get_price("Price: ")
            try:
                add_menu_item(data, restaurant["id"], name, price)
            except ValueError as error:
                print("  " + str(error))
            else:
                save_changes(data)
                print(f"  Added {name}.")
        else:
            names = []
            for item in items:
                names.append(f"{item['name']} - {money(item['price'])}")
            position = pick_from(names, "No menu items yet.")
            if position != -1:
                item = items[position]
                if choice == 3:
                    edit_menu_item(data, item)
                elif get_yes_no(f"Delete {item['name']}?"):
                    delete_menu_item(data, item["id"])
                    save_changes(data)
                    print("  Deleted.")


def show_sales(data):
    """Count the orders and add up the revenue."""
    revenue = 0
    for order in data["orders"]:
        revenue = revenue + order["total"]
    print(f"\n  Orders: {len(data['orders'])}")
    print(f"  Revenue: {money(revenue)}")


def admin_area(data):
    if not admin_login():
        print("  Too many wrong attempts.")
        return
    running = True
    while running:
        choice = show_menu("Admin", ["Places & Landmarks", "Restaurants", "Menus",
                                     "Orders & Revenue"], "Log out")
        if choice == 0:
            running = False
        elif choice == 1:
            manage_places(data)
        elif choice == 2:
            manage_restaurants(data)
        elif choice == 3:
            manage_menus(data)
        elif choice == 4:
            show_sales(data)


# ---------------------------------------------------------------- main program

def main():
    """The main menu. It repeats until the user chooses Exit."""
    data = load_data()
    if data is None:
        return
    print("\n" + LINE)
    print("  Welcome to QuickBite")
    print(LINE)
    running = True
    while running:
        choice = show_menu("MAIN MENU",
                           ["Browse restaurants & menus", "Order food",
                            "View past orders", "Admin"], "Exit")
        if choice == 0:
            print("\n  Thank you for using QuickBite. Goodbye!")
            running = False
        elif choice == 1:
            browse_menus(data)
        elif choice == 2:
            order_food(data)
        elif choice == 3:
            view_orders(data)
        elif choice == 4:
            admin_area(data)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n\n  Goodbye!")
