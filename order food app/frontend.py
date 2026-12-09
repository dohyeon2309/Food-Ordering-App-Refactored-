"""
frontend.py - QuickBite graphical interface (tkinter)

The same food ordering system as food_app.py, but with windows and buttons.
It uses only tkinter, which comes with Python, so nothing needs to be installed.
All data work (saving, billing, validation) is done by functions in food_app.py.

Run it with:   python frontend.py

The bar at the bottom is the MAIN MENU:  Home | Cart | Admin | Exit
The program keeps running until the user clicks Exit.
Admin password: admin123 (set in food_app.py)
"""
import datetime
import tkinter as tk
from tkinter import ttk, messagebox

import food_app as app

# ---------------------------------------------------------------- colours and fonts
# Every piece of text gets an explicit colour, so nothing can turn out invisible.
ORANGE = "#E95322"
DARK_ORANGE = "#A82E0A"      # darker orange, used for text on pale buttons
LIGHT_ORANGE = "#FFDECF"
YELLOW = "#F5CB58"
LIGHT_YELLOW = "#F3E9B5"
BROWN = "#391713"
OFFWHITE = "#F8F8F8"
ERROR_RED = "#B00020"
FONT = "Segoe UI"

# Style name -> (background colour, text colour) for buttons
BUTTON_STYLES = {
    "orange": (ORANGE, "white"),
    "light": (LIGHT_ORANGE, DARK_ORANGE),
    "yellow": (YELLOW, ORANGE),
    "chip": (LIGHT_YELLOW, BROWN),
}

# What the program remembers while it runs
state = {
    "data": None,               # all the data (loaded from food_app.json)
    "cart": {},                 # {menu_item_id: quantity}
    "cart_restaurant": None,    # a cart can only hold food from ONE restaurant
    "place_index": 0,           # which place is chosen on the home screen
    "restaurant_id": None,      # which restaurant is chosen on the home screen
    "is_admin": False,
    "admin_tab": 0,             # 0 places, 1 restaurants, 2 menus, 3 orders
    "admin_restaurant_index": 0,
    "flash": "",                # a one-time success message in the admin area
}
ui = {}                         # the main widgets (window, scroll area, nav buttons...)


# ---------------------------------------------------------------- small helper functions

def money(amount):
    return app.money(amount)


def greeting():
    """A greeting that depends on the time of day."""
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good Morning", "Rise and shine! It's breakfast time"
    if hour < 18:
        return "Good Afternoon", "Hungry? It's lunch time"
    return "Good Evening", "Time for a good dinner"


def make_label(parent, text, size=11, bold=False, color=BROWN, bg=OFFWHITE, **options):
    if bold:
        weight = "bold"
    else:
        weight = "normal"
    return tk.Label(parent, text=text, bg=bg, fg=color, font=(FONT, size, weight), **options)


def make_button(parent, text, command, style="orange", size=11):
    bg, fg = BUTTON_STYLES[style]
    return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                     activebackground=bg, activeforeground=fg, font=(FONT, size, "bold"),
                     relief="flat", bd=0, padx=14, pady=6, cursor="hand2")


def make_entry(parent, show=""):
    return tk.Entry(parent, font=(FONT, 12), bg="white", fg=BROWN, insertbackground=BROWN,
                    relief="solid", bd=1, show=show)


def make_combobox(parent, values, selected=0):
    box = ttk.Combobox(parent, values=values, state="readonly", font=(FONT, 12))
    if len(values) > 0:
        box.current(selected)
    return box


def make_sheet(parent):
    """The off-white rounded-looking panel that holds each screen."""
    sheet = tk.Frame(parent, bg=OFFWHITE, padx=20, pady=20)
    sheet.pack(fill="x", padx=16, pady=(10, 16))
    return sheet


def make_letter_tile(parent, name, font_size):
    """A light-yellow tile with the first letter (used instead of photos)."""
    return tk.Label(parent, text=name[:1].upper(), bg=LIGHT_YELLOW, fg=ORANGE,
                    font=(FONT, font_size, "bold"))


def draw_divider(parent, color=BROWN):
    tk.Frame(parent, height=1, bg=color).pack(fill="x", pady=6)


def draw_bill_row(parent, left, right, bg, fg, size=12, bold=False):
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x", pady=2)
    make_label(row, left, size, bold, fg, bg).pack(side="left")
    make_label(row, right, size, bold, fg, bg).pack(side="right")


def draw_bill(parent, bill, lines=(), bg=OFFWHITE, fg=BROWN):
    """Item lines (optional) and the billing summary."""
    box = tk.Frame(parent, bg=bg)
    box.pack(fill="x", pady=6)
    for line in lines:
        draw_bill_row(box, f"{line['qty']} x {line['name']}",
                      money(line["price"] * line["qty"]), bg, fg, 11, True)
    if len(lines) > 0:
        draw_divider(box, fg)
    draw_bill_row(box, "Subtotal", money(bill["subtotal"]), bg, fg)
    draw_bill_row(box, "Delivery", money(bill["delivery_fee"]), bg, fg)
    draw_bill_row(box, f"Tax ({int(app.TAX_RATE * 100)}%)", money(bill["tax"]), bg, fg)
    draw_divider(box, fg)
    draw_bill_row(box, "Total", money(bill["total"]), bg, fg, 13, True)


def show_message(text):
    """Show a short message in the strip above the main menu for 2.5 seconds."""
    status = ui["status"]
    status.config(text=text, bg=BROWN, fg="white")
    if "status_timer" in ui:
        ui["root"].after_cancel(ui["status_timer"])
    ui["status_timer"] = ui["root"].after(2500, lambda: status.config(text="", bg=YELLOW))


def new_screen():
    """Clear the page so a new screen can be drawn. Returns the empty page."""
    for widget in ui["page"].winfo_children():
        widget.destroy()
    ui["canvas"].yview_moveto(0)
    return ui["page"]


def set_current_page(name):
    """Highlight the matching main-menu button and update the cart count."""
    if name in ("cart", "checkout", "receipt"):
        name = "cart"
    count = sum(state["cart"].values())
    ui["nav"]["cart"].config(text=f"Cart ({count})")
    for key in ui["nav"]:
        if key == name:
            ui["nav"][key].config(fg=YELLOW)
        else:
            ui["nav"][key].config(fg="white")


# ---------------------------------------------------------------- window and main menu

def build_window():
    """Create the window, the scrolling area and the main menu bar."""
    root = tk.Tk()
    root.title("QuickBite")
    root.geometry("580x820")
    root.minsize(480, 560)
    root.configure(bg=YELLOW)
    ui["root"] = root

    # Make the drop-down lists readable too
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TCombobox", fieldbackground="white", background=LIGHT_YELLOW,
                    foreground=BROWN, arrowcolor=BROWN, padding=6)
    style.map("TCombobox", fieldbackground=[("readonly", "white")],
              foreground=[("readonly", BROWN)], selectbackground=[("readonly", "white")],
              selectforeground=[("readonly", BROWN)])
    root.option_add("*TCombobox*Listbox.background", "white")
    root.option_add("*TCombobox*Listbox.foreground", BROWN)
    root.option_add("*TCombobox*Listbox.selectBackground", ORANGE)
    root.option_add("*TCombobox*Listbox.selectForeground", "white")
    root.option_add("*TCombobox*Listbox.font", (FONT, 12))

    # MAIN MENU bar at the bottom (packed first so it stays at the bottom)
    nav = tk.Frame(root, bg=ORANGE)
    nav.pack(side="bottom", fill="x")
    ui["nav"] = {}
    menu_items = [("home", "Home", show_home), ("cart", "Cart (0)", show_cart),
                  ("admin", "Admin", show_admin), ("exit", "Exit", exit_app)]
    for key, text, command in menu_items:
        button = tk.Button(nav, text=text, command=command, bg=ORANGE, fg="white",
                           activebackground=ORANGE, activeforeground=YELLOW,
                           font=(FONT, 12, "bold"), relief="flat", bd=0, pady=12, cursor="hand2")
        button.pack(side="left", expand=True, fill="x")
        ui["nav"][key] = button

    # Message strip above the main menu
    ui["status"] = tk.Label(root, text="", bg=YELLOW, fg="white", font=(FONT, 11, "bold"))
    ui["status"].pack(side="bottom", fill="x")

    # Scrolling area: a canvas that holds one frame (the "page")
    canvas = tk.Canvas(root, bg=YELLOW, highlightthickness=0)
    scrollbar = tk.Scrollbar(root, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    page = tk.Frame(canvas, bg=YELLOW)
    window_id = canvas.create_window((0, 0), window=page, anchor="nw")
    page.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window_id, width=event.width))
    root.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(int(-event.delta / 120), "units"))
    ui["canvas"] = canvas
    ui["page"] = page

    root.protocol("WM_DELETE_WINDOW", exit_app)


def exit_app():
    """Main menu option: Exit."""
    if messagebox.askyesno("Exit", "Do you want to exit QuickBite?"):
        ui["root"].destroy()


# ---------------------------------------------------------------- customer screens

def show_home():
    data = state["data"]
    page = new_screen()
    set_current_page("home")

    title, subtitle = greeting()
    make_label(page, title, 26, True, BROWN, YELLOW).pack(anchor="w", padx=20, pady=(20, 0))
    make_label(page, subtitle, 12, False, BROWN, YELLOW).pack(anchor="w", padx=20)

    if len(data["places"]) == 0:
        sheet = make_sheet(page)
        make_label(sheet, "No locations yet. The admin needs to add some.").pack()
        return

    # Where are you?
    if state["place_index"] >= len(data["places"]):
        state["place_index"] = 0
    names = []
    for place in data["places"]:
        names.append(f"{place['name']} ({place['kind']})")
    place_box = make_combobox(page, names, state["place_index"])
    place_box.pack(fill="x", padx=20, pady=(12, 0))
    place_box.bind("<<ComboboxSelected>>", lambda event: choose_place(place_box.current()))
    place = data["places"][state["place_index"]]

    sheet = make_sheet(page)
    restaurants = app.restaurants_at(data, place["id"])
    if len(restaurants) == 0:
        make_label(sheet, f"No restaurants near {place['name']} yet.").pack()
        return

    # Restaurant buttons: the chosen one is orange
    ids = []
    for restaurant in restaurants:
        ids.append(restaurant["id"])
    if state["restaurant_id"] not in ids:
        state["restaurant_id"] = ids[0]
    chosen = app.find_by_id(restaurants, state["restaurant_id"])

    chips = tk.Frame(sheet, bg=OFFWHITE)
    chips.pack(fill="x")
    chips.columnconfigure(0, weight=1)
    chips.columnconfigure(1, weight=1)
    for index in range(len(restaurants)):
        restaurant = restaurants[index]
        if restaurant["id"] == state["restaurant_id"]:
            style = "orange"
        else:
            style = "chip"
        # "rid=..." remembers WHICH restaurant this button belongs to
        button = make_button(chips, restaurant["name"],
                             lambda rid=restaurant["id"]: choose_restaurant(rid), style)
        button.grid(row=index // 2, column=index % 2, padx=4, pady=4, sticky="ew")

    # Orange banner with the restaurant name
    banner = tk.Frame(sheet, bg=ORANGE, padx=20, pady=16)
    banner.pack(fill="x", pady=10)
    make_label(banner, chosen["name"], 20, True, "white", ORANGE).pack(anchor="w")
    make_label(banner, f"Delivering near {place['name']}", 11, False, "white", ORANGE).pack(anchor="w")

    # The menu: two food cards per row
    make_label(sheet, "Menu", 16, True).pack(anchor="w")
    items = app.menu_of(data, chosen["id"])
    if len(items) == 0:
        make_label(sheet, "This restaurant has no menu items yet.").pack(anchor="w", pady=8)
        return
    cards = tk.Frame(sheet, bg=OFFWHITE)
    cards.pack(fill="x")
    cards.columnconfigure(0, weight=1, uniform="card")
    cards.columnconfigure(1, weight=1, uniform="card")
    for index in range(len(items)):
        item = items[index]
        card = tk.Frame(cards, bg=OFFWHITE)
        card.grid(row=index // 2, column=index % 2, padx=6, pady=8, sticky="nsew")
        make_letter_tile(card, item["name"], 36).pack(fill="x", ipady=18)
        row = tk.Frame(card, bg=OFFWHITE)
        row.pack(fill="x", pady=6)
        make_label(row, item["name"], 12, True).pack(side="left")
        make_label(row, money(item["price"]), 12, False, ORANGE).pack(side="right")
        make_button(card, "+  Add to cart",
                    lambda item=item: add_to_cart(chosen["id"], item)).pack(fill="x")


def choose_place(index):
    state["place_index"] = index
    state["restaurant_id"] = None
    show_home()


def choose_restaurant(restaurant_id):
    state["restaurant_id"] = restaurant_id
    show_home()


def add_to_cart(restaurant_id, item):
    cart = state["cart"]
    if state["cart_restaurant"] != restaurant_id:
        if len(cart) > 0:
            messagebox.showinfo("Cart", "Your cart had items from another restaurant, "
                                        "so it was emptied.")
        cart.clear()
        state["cart_restaurant"] = restaurant_id
    cart[item["id"]] = cart.get(item["id"], 0) + 1
    set_current_page("home")
    show_message(f"Added {item['name']} to your cart.")


def change_qty(item_id, step):
    cart = state["cart"]
    cart[item_id] = cart.get(item_id, 0) + step
    if cart[item_id] <= 0:
        del cart[item_id]
    show_cart()


def show_cart():
    data = state["data"]
    page = new_screen()
    set_current_page("cart")
    lines = app.cart_to_lines(data, state["cart"])

    panel = tk.Frame(page, bg=ORANGE, padx=20, pady=20)
    panel.pack(fill="x", padx=16, pady=16)
    make_label(panel, "Cart", 22, True, "white", ORANGE).pack()

    if len(lines) == 0:
        make_label(panel, "Your cart is empty.", 13, False, "white", ORANGE).pack(pady=10)
        make_button(panel, "Browse food", show_home, "yellow", 13).pack(pady=6)
        return

    count = 0
    for line in lines:
        count = count + line["qty"]
    if count == 1:
        word = "item"
    else:
        word = "items"
    make_label(panel, f"You have {count} {word} in the cart", 12, False, "white", ORANGE).pack()
    draw_divider(panel, "white")

    for line in lines:
        row = tk.Frame(panel, bg=ORANGE)
        row.pack(fill="x", pady=6)
        tile = make_letter_tile(row, line["name"], 20)
        tile.config(width=3)
        tile.pack(side="left", ipady=8)
        text = tk.Frame(row, bg=ORANGE)
        text.pack(side="left", padx=10)
        make_label(text, line["name"], 12, True, "white", ORANGE).pack(anchor="w")
        make_label(text, money(line["price"]), 11, False, "white", ORANGE).pack(anchor="w")
        make_button(row, "+", lambda i=line["id"]: change_qty(i, 1), "yellow").pack(side="right")
        make_label(row, str(line["qty"]), 13, True, "white", ORANGE).pack(side="right", padx=8)
        make_button(row, "-", lambda i=line["id"]: change_qty(i, -1), "yellow").pack(side="right")
        draw_divider(panel, "white")

    draw_bill(panel, app.compute_bill(lines), (), ORANGE, "white")
    make_button(panel, "Checkout", show_checkout, "yellow", 14).pack(pady=10)


def show_checkout():
    data = state["data"]
    page = new_screen()
    set_current_page("checkout")
    lines = app.cart_to_lines(data, state["cart"])

    make_button(page, "<  Back to cart", show_cart, "chip").pack(anchor="w", padx=16, pady=(16, 0))
    make_label(page, "Confirm Order", 24, True, BROWN, YELLOW).pack(pady=8)
    sheet = make_sheet(page)

    if len(lines) == 0:
        make_label(sheet, "Your cart is empty.").pack(pady=8)
        make_button(sheet, "Browse food", show_home).pack()
        return

    make_label(sheet, "Shipping Address", 15, True).pack(anchor="w")
    make_label(sheet, "Your name").pack(anchor="w", pady=(8, 0))
    name_entry = make_entry(sheet)
    name_entry.pack(fill="x")
    make_label(sheet, "Deliver near").pack(anchor="w", pady=(8, 0))
    place_names = []
    for place in state["data"]["places"]:
        place_names.append(place["name"])
    near_box = make_combobox(sheet, place_names, state["place_index"])
    near_box.pack(fill="x")
    make_label(sheet, "Street / building / unit").pack(anchor="w", pady=(8, 0))
    street_entry = make_entry(sheet)
    street_entry.pack(fill="x")

    make_label(sheet, "Order Summary", 15, True).pack(anchor="w", pady=(16, 0))
    draw_bill(sheet, app.compute_bill(lines), lines)

    error_label = make_label(sheet, "", 11, True, ERROR_RED)
    error_label.pack(pady=4)
    make_button(sheet, "Place Order",
                lambda: submit_order(name_entry, near_box, street_entry, error_label),
                "orange", 14).pack(pady=4)
    make_button(sheet, "Edit cart", show_cart, "light").pack(pady=4)


def submit_order(name_entry, near_box, street_entry, error_label):
    """Check the form. If it is fine, save the order and show the receipt."""
    data = state["data"]
    name = name_entry.get().strip()
    street = street_entry.get().strip()
    lines = app.cart_to_lines(data, state["cart"])

    if name == "":
        error_label.config(text="Your name is required.")
        return
    if street == "":
        error_label.config(text="Delivery address is required.")
        return
    if len(lines) == 0:
        error_label.config(text="Your cart is empty.")
        return
    restaurant = app.find_by_id(data["restaurants"], state["cart_restaurant"])
    if restaurant is None:
        error_label.config(text="That restaurant no longer exists.")
        return

    address = f"{street}, near {near_box.get()}"
    try:
        order = app.create_order(data, name, address, restaurant["name"], lines)
    except ValueError as error:
        error_label.config(text=str(error))
        return
    except OSError:
        error_label.config(text="Sorry, your order could not be saved. Please try again.")
        return
    state["cart"] = {}
    state["cart_restaurant"] = None
    show_receipt(order)


def show_receipt(order):
    page = new_screen()
    set_current_page("receipt")
    make_label(page, "Order Confirmed!", 24, True, BROWN, YELLOW).pack(pady=(20, 8))
    sheet = make_sheet(page)
    make_label(sheet, f"Order #{order['id']} placed! Your food from {order['restaurant']} "
                      "is on the way.", 12, True, ORANGE, wraplength=420, justify="left").pack(anchor="w")
    make_label(sheet, f"{order['created_at']}  |  {order['customer']}").pack(anchor="w", pady=(6, 0))
    make_label(sheet, order["address"], wraplength=420, justify="left").pack(anchor="w")
    draw_bill(sheet, order, order["items"])
    make_button(sheet, "Back to home", show_home, "orange", 13).pack(pady=8)


# ---------------------------------------------------------------- admin screens

def show_admin():
    page = new_screen()
    set_current_page("admin")
    make_label(page, "Admin", 24, True, BROWN, YELLOW).pack(pady=(20, 8))
    sheet = make_sheet(page)

    if not state["is_admin"]:
        make_label(sheet, "Admin password", 12, True).pack(anchor="w")
        password_entry = make_entry(sheet, show="*")
        password_entry.pack(fill="x", pady=6)
        error_label = make_label(sheet, "", 11, True, ERROR_RED)
        error_label.pack()
        make_button(sheet, "Log in",
                    lambda: try_login(password_entry, error_label)).pack(pady=6)
        password_entry.bind("<Return>", lambda event: try_login(password_entry, error_label))
        password_entry.focus_set()
        return

    if state["flash"] != "":
        make_label(sheet, state["flash"], 12, True, "#1B7A3A").pack(anchor="w", pady=(0, 6))
        state["flash"] = ""
    make_button(sheet, "Log out of admin", log_out, "light").pack(anchor="w", pady=(0, 10))

    # Tab buttons
    tab_names = ["Places", "Restaurants", "Menus", "Orders"]
    tabs = tk.Frame(sheet, bg=OFFWHITE)
    tabs.pack(fill="x", pady=(0, 10))
    for index in range(len(tab_names)):
        if index == state["admin_tab"]:
            style = "orange"
        else:
            style = "chip"
        button = make_button(tabs, tab_names[index], lambda i=index: choose_tab(i), style)
        button.pack(side="left", expand=True, fill="x", padx=2)

    body = tk.Frame(sheet, bg=OFFWHITE)
    body.pack(fill="x")
    if state["admin_tab"] == 0:
        admin_places(body)
    elif state["admin_tab"] == 1:
        admin_restaurants(body)
    elif state["admin_tab"] == 2:
        admin_menus(body)
    else:
        admin_orders(body)


def try_login(password_entry, error_label):
    if password_entry.get() == app.ADMIN_PASSWORD:
        state["is_admin"] = True
        show_admin()
    else:
        error_label.config(text="Wrong password.")


def log_out():
    state["is_admin"] = False
    show_admin()


def choose_tab(index):
    state["admin_tab"] = index
    show_admin()


def finish_admin_change(message):
    """Save the data, remember a success message and redraw the admin screen."""
    try:
        app.save_data(state["data"])
    except OSError:
        messagebox.showwarning("Not saved", "The change could not be saved to food_app.json.")
    state["flash"] = message
    show_admin()


def draw_admin_row(parent, text, buttons):
    """One line in an admin list: some text and one or more buttons."""
    row = tk.Frame(parent, bg=OFFWHITE)
    row.pack(fill="x", pady=4)
    make_label(row, text, 11, True, wraplength=250, justify="left").pack(side="left")
    for label, command in buttons:
        make_button(row, label, command, "light", 10).pack(side="right", padx=2)


# ---- Places & Landmarks

def admin_places(body):
    make_label(body, "Add a place or landmark", 14, True).pack(anchor="w")
    make_label(body, "Name").pack(anchor="w", pady=(6, 0))
    name_entry = make_entry(body)
    name_entry.pack(fill="x")
    kind_var = tk.StringVar(value=app.PLACE_KINDS[0])
    kinds = tk.Frame(body, bg=OFFWHITE)
    kinds.pack(anchor="w", pady=6)
    for kind in app.PLACE_KINDS:
        tk.Radiobutton(kinds, text=kind, variable=kind_var, value=kind, bg=OFFWHITE, fg=BROWN,
                       activebackground=OFFWHITE, activeforeground=BROWN, selectcolor="white",
                       font=(FONT, 11)).pack(side="left", padx=(0, 12))
    make_button(body, "Add", lambda: add_place_clicked(name_entry, kind_var)).pack(anchor="w")

    make_label(body, "Current places & landmarks", 14, True).pack(anchor="w", pady=(16, 4))
    if len(state["data"]["places"]) == 0:
        make_label(body, "No places yet.").pack(anchor="w")
    for place in state["data"]["places"]:
        draw_admin_row(body, f"{place['name']}  ({place['kind']})",
                       [("Delete", lambda p=place: delete_place_clicked(p))])


def add_place_clicked(name_entry, kind_var):
    name = name_entry.get().strip()
    try:
        app.add_place(state["data"], name, kind_var.get())
    except ValueError as error:
        messagebox.showwarning("Cannot add", str(error))
        return
    finish_admin_change(f"Added {name}.")


def delete_place_clicked(place):
    question = f"Delete {place['name']} and all its restaurants and menus?"
    if messagebox.askyesno("Delete", question):
        app.delete_place(state["data"], place["id"])
        finish_admin_change(f"Deleted {place['name']}.")


# ---- Restaurants

def admin_restaurants(body):
    data = state["data"]
    if len(data["places"]) == 0:
        make_label(body, "Add a place or landmark first.").pack(anchor="w")
        return
    make_label(body, "Add a restaurant", 14, True).pack(anchor="w")
    make_label(body, "Restaurant name").pack(anchor="w", pady=(6, 0))
    name_entry = make_entry(body)
    name_entry.pack(fill="x")
    make_label(body, "Location").pack(anchor="w", pady=(6, 0))
    names = []
    for place in data["places"]:
        names.append(place["name"])
    place_box = make_combobox(body, names)
    place_box.pack(fill="x", pady=(0, 6))
    make_button(body, "Add", lambda: add_restaurant_clicked(name_entry, place_box)).pack(anchor="w")

    make_label(body, "Current restaurants", 14, True).pack(anchor="w", pady=(16, 4))
    if len(data["restaurants"]) == 0:
        make_label(body, "No restaurants yet.").pack(anchor="w")
    for restaurant in data["restaurants"]:
        place = app.find_by_id(data["places"], restaurant["place_id"])
        draw_admin_row(body, f"{restaurant['name']}  -  {place['name']}",
                       [("Delete", lambda r=restaurant: delete_restaurant_clicked(r))])


def add_restaurant_clicked(name_entry, place_box):
    name = name_entry.get().strip()
    place = state["data"]["places"][place_box.current()]
    try:
        app.add_restaurant(state["data"], name, place["id"])
    except ValueError as error:
        messagebox.showwarning("Cannot add", str(error))
        return
    finish_admin_change(f"Added {name}.")


def delete_restaurant_clicked(restaurant):
    if messagebox.askyesno("Delete", f"Delete {restaurant['name']} and its whole menu?"):
        app.delete_restaurant(state["data"], restaurant["id"])
        finish_admin_change(f"Deleted {restaurant['name']}.")


# ---- Menus

def admin_menus(body):
    data = state["data"]
    if len(data["restaurants"]) == 0:
        make_label(body, "Add a restaurant first.").pack(anchor="w")
        return
    if state["admin_restaurant_index"] >= len(data["restaurants"]):
        state["admin_restaurant_index"] = 0
    names = []
    for restaurant in data["restaurants"]:
        place = app.find_by_id(data["places"], restaurant["place_id"])
        names.append(f"{restaurant['name']} ({place['name']})")
    make_label(body, "Restaurant", 12, True).pack(anchor="w")
    restaurant_box = make_combobox(body, names, state["admin_restaurant_index"])
    restaurant_box.pack(fill="x", pady=(0, 10))
    restaurant_box.bind("<<ComboboxSelected>>", lambda event: choose_menu_restaurant(restaurant_box.current()))
    restaurant = data["restaurants"][state["admin_restaurant_index"]]

    make_label(body, "Add a food item", 14, True).pack(anchor="w")
    make_label(body, "Food name").pack(anchor="w", pady=(6, 0))
    name_entry = make_entry(body)
    name_entry.pack(fill="x")
    make_label(body, f"Price ({app.CURRENCY})").pack(anchor="w", pady=(6, 0))
    price_entry = make_entry(body)
    price_entry.pack(fill="x", pady=(0, 6))
    make_button(body, "Add to menu",
                lambda: add_item_clicked(restaurant, name_entry, price_entry)).pack(anchor="w")

    make_label(body, "Current menu", 14, True).pack(anchor="w", pady=(16, 4))
    items = app.menu_of(data, restaurant["id"])
    if len(items) == 0:
        make_label(body, "No menu items yet.").pack(anchor="w")
    for item in items:
        draw_admin_row(body, f"{item['name']}  -  {money(item['price'])}",
                       [("Delete", lambda i=item: delete_item_clicked(i)),
                        ("Edit", lambda i=item: open_edit_dialog(i))])


def choose_menu_restaurant(index):
    state["admin_restaurant_index"] = index
    show_admin()


def add_item_clicked(restaurant, name_entry, price_entry):
    name = name_entry.get().strip()
    try:
        app.add_menu_item(state["data"], restaurant["id"], name, price_entry.get())
    except ValueError as error:
        messagebox.showwarning("Cannot add", str(error))
        return
    finish_admin_change(f"Added {name}.")


def delete_item_clicked(item):
    if messagebox.askyesno("Delete", f"Remove {item['name']} from the menu?"):
        state["data"]["menu_items"].remove(item)
        finish_admin_change(f"Deleted {item['name']}.")


def open_edit_dialog(item):
    """A small pop-up window to change a menu item's name and price."""
    dialog = tk.Toplevel(ui["root"])
    dialog.title("Edit item")
    dialog.configure(bg=OFFWHITE)
    dialog.geometry(f"+{ui['root'].winfo_x() + 120}+{ui['root'].winfo_y() + 160}")
    dialog.grab_set()
    box = tk.Frame(dialog, bg=OFFWHITE, padx=24, pady=20)
    box.pack()
    make_label(box, "Food name").pack(anchor="w")
    name_entry = make_entry(box)
    name_entry.insert(0, item["name"])
    name_entry.pack(fill="x", pady=(0, 8))
    make_label(box, f"Price ({app.CURRENCY})").pack(anchor="w")
    price_entry = make_entry(box)
    price_entry.insert(0, str(item["price"]))
    price_entry.pack(fill="x", pady=(0, 12))
    make_button(box, "Save changes",
                lambda: save_item_edit(dialog, item, name_entry, price_entry)).pack()


def save_item_edit(dialog, item, name_entry, price_entry):
    name = name_entry.get().strip()
    try:
        app.update_menu_item(state["data"], item["id"], name, price_entry.get())
    except ValueError as error:
        messagebox.showwarning("Cannot save", str(error), parent=dialog)
        return
    dialog.destroy()
    finish_admin_change(f"Updated {name}.")


# ---- Orders & billing

def admin_orders(body):
    orders = state["data"]["orders"][::-1]      # newest first
    revenue = 0
    for order in orders:
        revenue = revenue + order["total"]
    totals = tk.Frame(body, bg=OFFWHITE)
    totals.pack(fill="x")
    make_label(totals, f"Orders: {len(orders)}", 14, True).pack(side="left")
    make_label(totals, f"Revenue: {money(revenue)}", 14, True, ORANGE).pack(side="right")

    if len(orders) == 0:
        make_label(body, "No orders yet.").pack(anchor="w", pady=10)
    for order in orders:
        draw_divider(body, LIGHT_YELLOW)
        make_label(body, f"#{order['id']}  |  {order['customer']}  |  {order['restaurant']}",
                   12, True).pack(anchor="w")
        make_label(body, f"{order['created_at']}  |  Deliver to: {order['address']}",
                   10, False, BROWN, wraplength=440, justify="left").pack(anchor="w")
        for item in order["items"]:
            make_label(body, f"   {item['qty']} x {item['name']}   {money(item['price'] * item['qty'])}",
                       10).pack(anchor="w")
        make_label(body, f"Total: {money(order['total'])}", 11, True, ORANGE).pack(anchor="e")


# ---------------------------------------------------------------- start the program

def main():
    build_window()
    data = app.load_data()
    if data is None:
        messagebox.showerror("QuickBite", "The data file could not be read.\n"
                                          "Fix or rename food_app.json and try again.")
        ui["root"].destroy()
        return
    state["data"] = data
    show_home()
    ui["root"].mainloop()


if __name__ == "__main__":
    main()
