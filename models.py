import json
import os
from datetime import datetime


class Product:
    def __init__(self, product_id: int, name: str, category: str, price: float, stock: int):
        if price < 0:
            raise ValueError("Price cannot be negative.")
        if stock < 0:
            raise ValueError("Stock cannot be negative.")
        self.product_id = int(product_id)
        self.name = str(name)
        self.category = str(category)
        self.price = float(price)
        self.stock = int(stock)

    def to_dict(self) -> dict:
        return {
            "product_id": self.product_id,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "stock": self.stock,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Product":
        return cls(
            product_id=data["product_id"],
            name=data["name"],
            category=data["category"],
            price=data["price"],
            stock=data["stock"],
        )


class OrderItem:
    def __init__(self, product: Product, quantity: int):
        if quantity <= 0:
            raise ValueError("Quantity must be greater than zero.")
        self.product = product
        self.quantity = int(quantity)

    @property
    def sub_total(self) -> float:
        return round(self.product.price * self.quantity, 2)


class SaleRecord:
    def __init__(self, sale_id: int, items: list, total: float, payment_method: str, timestamp: str = None):
        self.sale_id = sale_id
        self.items = items
        self.total = round(float(total), 2)
        self.payment_method = payment_method
        self.timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DataStorage:
    def __init__(self, filepath: str = "pos_data.json"):
        self.filepath = filepath

    def default_products(self) -> list:
        return [
            Product(101, "Milk 1L", "Dairy", 25.0, 50),
            Product(102, "White Bread", "Bakery", 12.0, 40),
            Product(103, "Cheddar Cheese", "Dairy", 65.0, 30),
            Product(104, "Olive Oil 500ml", "Oils", 140.0, 20),
            Product(105, "Basmati Rice 1kg", "Grains", 48.0, 60),
            Product(106, "Orange Juice 1L", "Beverages", 30.0, 35),
            Product(107, "Dark Chocolate", "Snacks", 35.0, 45),
            Product(108, "Green Tea Pack", "Beverages", 28.0, 25),
        ]

    def load_products(self) -> list:
        if not os.path.exists(self.filepath):
            products = self.default_products()
            self.save_products(products)
            return products
        with open(self.filepath, "r", encoding="utf-8") as f:
            raw_list = json.load(f)
        return [Product.from_dict(item) for item in raw_list]

    def save_products(self, products: list) -> None:
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump([p.to_dict() for p in products], f, indent=2)