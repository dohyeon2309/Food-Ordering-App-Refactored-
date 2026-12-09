"""
test_food_app.py - automatic tests for food_app.py

Run with:   python test_food_app.py
Uses only Python's built-in unittest module. It saves to a temporary file,
so your real food_app.json is never touched.
"""
import json
import os
import tempfile
import unittest

import food_app as app


class FoodAppTests(unittest.TestCase):

    def setUp(self):
        # point the program at a throw-away data file
        self.folder = tempfile.TemporaryDirectory()
        self.real_file = app.DATA_FILE
        app.DATA_FILE = os.path.join(self.folder.name, "test.json")
        self.data = app.new_data()
        app.add_sample_data(self.data)

    def tearDown(self):
        app.DATA_FILE = self.real_file
        self.folder.cleanup()

    # ---- billing
    def test_bill_adds_delivery_and_tax(self):
        bill = app.compute_bill([{"price": 100, "qty": 2}, {"price": 50.5, "qty": 1}])
        self.assertEqual(bill, {"subtotal": 250.5, "delivery_fee": 49.0,
                                "tax": 30.06, "total": 329.56})

    def test_empty_bill_is_zero(self):
        self.assertEqual(app.compute_bill([])["total"], 0)

    # ---- price validation
    def test_bad_prices_are_rejected(self):
        for bad in ["abc", "", "-5", "0", "nan", "inf", "1e999", "999999999"]:
            with self.assertRaises(ValueError, msg=bad):
                app.parse_price(bad)

    def test_good_prices_are_accepted(self):
        self.assertEqual(app.parse_price(" 49.504 "), 49.5)
        self.assertEqual(app.parse_price("75"), 75.0)

    # ---- names
    def test_blank_and_too_long_names_are_rejected(self):
        with self.assertRaises(ValueError):
            app.add_place(self.data, "   ", "Place")
        with self.assertRaises(ValueError):
            app.add_place(self.data, "x" * 31, "Place")

    def test_duplicate_names_are_rejected(self):
        with self.assertRaises(ValueError):
            app.add_place(self.data, "city center", "Place")
        with self.assertRaises(ValueError):
            app.add_restaurant(self.data, "BURGER BARN", 1)
        with self.assertRaises(ValueError):
            app.add_menu_item(self.data, 1, "fries", 10)

    def test_same_restaurant_name_is_fine_at_another_place(self):
        app.add_restaurant(self.data, "Burger Barn", 2)

    def test_unknown_parents_are_rejected(self):
        with self.assertRaises(ValueError):
            app.add_restaurant(self.data, "Ghost Kitchen", 999)
        with self.assertRaises(ValueError):
            app.add_menu_item(self.data, 999, "Ghost Dish", 10)

    # ---- editing and deleting
    def test_update_menu_item(self):
        app.update_menu_item(self.data, 1, "Cheese Burger", "130")
        item = app.find_by_id(self.data["menu_items"], 1)
        self.assertEqual((item["name"], item["price"]), ("Cheese Burger", 130.0))

    def test_update_cannot_take_another_items_name(self):
        with self.assertRaises(ValueError):
            app.update_menu_item(self.data, 1, "Fries", 10)

    def test_delete_place_removes_restaurants_and_menus(self):
        app.delete_place(self.data, 1)
        self.assertEqual(len(self.data["places"]), 1)
        self.assertEqual(len(self.data["restaurants"]), 1)
        self.assertEqual(len(self.data["menu_items"]), 2)

    def test_deleting_something_missing_does_not_crash(self):
        app.delete_place(self.data, 999)
        app.delete_restaurant(self.data, 999)
        app.delete_menu_item(self.data, 999)

    # ---- orders
    def test_order_is_saved_with_its_own_prices(self):
        lines = app.cart_to_lines(self.data, {1: 2, 2: 1})
        order = app.create_order(self.data, "Een", "Street 1, near City Center", "Burger Barn", lines)
        app.update_menu_item(self.data, 1, "Classic Burger", 999)     # price changes later
        self.assertEqual(order["items"][0]["price"], 120)
        self.assertEqual(order["total"], 300 + 49 + 36)     # subtotal + delivery + 12% tax
        with open(app.DATA_FILE, encoding="utf-8") as file:
            self.assertEqual(len(json.load(file)["orders"]), 1)

    def test_empty_cart_cannot_be_ordered(self):
        with self.assertRaises(ValueError):
            app.create_order(self.data, "Een", "Street 1", "Burger Barn", [])

    def test_deleted_items_drop_out_of_the_cart(self):
        app.delete_menu_item(self.data, 2)
        lines = app.cart_to_lines(self.data, {1: 1, 2: 5})
        self.assertEqual(len(lines), 1)

    def test_failed_save_does_not_keep_the_order(self):
        lines = app.cart_to_lines(self.data, {1: 1})
        app.DATA_FILE = os.path.join(self.folder.name, "no_such_folder", "x.json")
        with self.assertRaises(OSError):
            app.create_order(self.data, "Een", "Street 1", "Burger Barn", lines)
        self.assertEqual(self.data["orders"], [])
        self.assertEqual(self.data["next_id"]["orders"], 1)

    # ---- loading the file
    def test_first_run_creates_sample_data(self):
        data = app.load_data()
        self.assertEqual(len(data["restaurants"]), 2)
        self.assertTrue(os.path.exists(app.DATA_FILE))

    def test_broken_json_is_reported_not_crashed(self):
        with open(app.DATA_FILE, "w") as file:
            file.write("{bad")
        self.assertIsNone(app.load_data())

    def test_wrong_shape_is_reported_not_crashed(self):
        for text in ["[]", '{"places": "oops"}', '{"places": [{"id": 1}]}']:
            with open(app.DATA_FILE, "w") as file:
                file.write(text)
            self.assertIsNone(app.load_data(), text)

    def test_missing_tables_and_old_counters_are_repaired(self):
        with open(app.DATA_FILE, "w") as file:
            json.dump({"places": [{"id": 7, "name": "A", "kind": "Place"}]}, file)
        data = app.load_data()
        self.assertEqual(data["orders"], [])
        self.assertEqual(data["next_id"]["places"], 8)

    def test_orphans_are_removed_on_load(self):
        with open(app.DATA_FILE, "w") as file:
            json.dump({"places": [],
                       "restaurants": [{"id": 1, "name": "R", "place_id": 5}]}, file)
        self.assertEqual(app.load_data()["restaurants"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
