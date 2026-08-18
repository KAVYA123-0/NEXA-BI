import sqlite3

conn = sqlite3.connect("business.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product TEXT,
    region TEXT,
    sales INTEGER,
    profit INTEGER
)
""")

data = [
    ("Laptop", "Chennai", 120000, 20000),
    ("Mobile", "Madurai", 80000, 12000),
    ("Tablet", "Chennai", 60000, 9000),
    ("Laptop", "Coimbatore", 150000, 25000),
    ("Mobile", "Chennai", 95000, 15000),
    ("Tablet", "Madurai", 50000, 7000),
    ("Laptop", "Madurai", 110000, 18000),
    ("Mobile", "Coimbatore", 90000, 14000)
]

cursor.executemany("""
INSERT INTO sales (product, region, sales, profit)
VALUES (?, ?, ?, ?)
""", data)

conn.commit()
conn.close()

print("Database created successfully!")