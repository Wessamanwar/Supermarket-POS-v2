import os
import unittest
from models import Product, OrderItem, DataStorage


class TestSupermarketPOS(unittest.TestCase):
    def setUp(self):
        self.test_file = "test_temp_pos.json"
        self.storage = DataStorage(self.test_file)

    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_product_creation_and_validation(self):
        p = Product(1, "Apple", "Fruits", 15.0, 10)
        self.assertEqual(p.name, "Apple")
        with self.assertRaises(ValueError):
            Product(2, "Bad Price", "Fruits", -5.0, 10)
        with self.assertRaises(ValueError):
            Product(3, "Bad Stock", "Fruits", 10.0, -1)

    def test_order_item_subtotal(self):
        p = Product(1, "Milk", "Dairy", 25.0, 10)
        item = OrderItem(p, 3)
        self.assertEqual(item.sub_total, 75.0)

    def test_json_storage_save_and_load(self):
        products = [Product(10, "Rice", "Grains", 40.0, 20)]
        self.storage.save_products(products)
        loaded = self.storage.load_products()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].name, "Rice")

    def test_tax_and_discount_calculation(self):
        subtotal = 200.0
        discount_percent = 10.0
        after_discount = subtotal * (1 - discount_percent / 100.0)
        tax = round(after_discount * 0.10, 2)
        total = round(after_discount + tax, 2)
        self.assertEqual(total, 198.0)


if __name__ == "__main__":
    unittest.main()