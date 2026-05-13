"""
Creates a DuckDB database at ./data/ecommerce.duckdb and seeds it with
synthetic e-commerce data (customers, products, orders, order_items, categories).

Run this once before starting the app:
    python db_setup.py
"""

import random
from pathlib import Path

import duckdb
from faker import Faker

DB_PATH = Path("data/ecommerce.duckdb")

fake = Faker()
Faker.seed(42)
random.seed(42)

CATEGORIES = [
    "Electronics",
    "Clothing",
    "Home & Kitchen",
    "Books",
    "Sports",
    "Toys",
    "Beauty",
]


def create_schema(conn):
    conn.execute("""
        CREATE OR REPLACE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name VARCHAR,
            email VARCHAR,
            country VARCHAR,
            signup_date DATE
        );
    """)
    conn.execute("""
        CREATE OR REPLACE TABLE categories (
            category_id INTEGER PRIMARY KEY,
            name VARCHAR
        );
    """)
    conn.execute("""
        CREATE OR REPLACE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name VARCHAR,
            category_id INTEGER,
            price DECIMAL(10, 2)
        );
    """)
    conn.execute("""
        CREATE OR REPLACE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date DATE,
            status VARCHAR
        );
    """)
    conn.execute("""
        CREATE OR REPLACE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            unit_price DECIMAL(10, 2)
        );
    """)


def seed_data(conn):
    # Categories
    cat_rows = [(i + 1, name) for i, name in enumerate(CATEGORIES)]
    conn.executemany("INSERT INTO categories VALUES (?, ?)", cat_rows)

    # Customers — bias toward US/UK/India so country-based queries return useful data
    country_pool = (
        ["United States"] * 30
        + ["United Kingdom"] * 15
        + ["India"] * 15
        + ["Canada"] * 10
        + ["Germany"] * 10
        + ["Australia"] * 10
        + ["France"] * 5
        + ["Brazil"] * 5
    )
    customer_rows = []
    for i in range(1, 101):
        customer_rows.append((
            i,
            fake.name(),
            fake.email(),
            random.choice(country_pool),
            fake.date_between(start_date="-2y", end_date="today"),
        ))
    conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customer_rows)

    # Products
    product_rows = []
    for i in range(1, 51):
        product_rows.append((
            i,
            fake.unique.catch_phrase()[:50],
            random.randint(1, len(CATEGORIES)),
            round(random.uniform(5, 500), 2),
        ))
    conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", product_rows)

    # Orders — most completed, some shipped/pending/cancelled
    status_pool = (
        ["completed"] * 60 + ["shipped"] * 20 + ["pending"] * 10 + ["cancelled"] * 10
    )
    order_rows = []
    for i in range(1, 501):
        order_rows.append((
            i,
            random.randint(1, 100),
            fake.date_between(start_date="-1y", end_date="today"),
            random.choice(status_pool),
        ))
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", order_rows)

    # Order items — 1 to 5 items per order, priced from the products table
    price_lookup = {
        row[0]: row[1]
        for row in conn.execute("SELECT product_id, price FROM products").fetchall()
    }

    item_rows = []
    item_id = 1
    for order_id in range(1, 501):
        for _ in range(random.randint(1, 5)):
            product_id = random.randint(1, 50)
            item_rows.append((
                item_id,
                order_id,
                product_id,
                random.randint(1, 3),
                price_lookup[product_id],
            ))
            item_id += 1
    conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", item_rows)


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = duckdb.connect(str(DB_PATH))
    print("Creating schema...")
    create_schema(conn)
    print("Seeding data...")
    seed_data(conn)

    print("\nRow counts:")
    for table in ["customers", "categories", "products", "orders", "order_items"]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<14} {count}")

    conn.close()
    print(f"\nDatabase ready at {DB_PATH}")


if __name__ == "__main__":
    main()
