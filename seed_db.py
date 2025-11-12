# seed_db.py — optional, for adding games table if you migrate DB
import sqlite3
conn = sqlite3.connect("database.db")
c = conn.cursor()
# create games table
c.execute("""
CREATE TABLE IF NOT EXISTS games (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT,
  price INTEGER,
  description TEXT
)
""")
games = [
  ("Space Blaster", 199, "Arcade shooter"),
  ("Car Racer", 299, "Racing fun"),
  ("Jungle Adventure", 249, "Platformer")
]
c.executemany("INSERT INTO games (title, price, description) VALUES (?, ?, ?)", games)
conn.commit()
conn.close()
print("seeded")
