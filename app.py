# app.py
"""
GameStore — Flask app
- Signup / Login (Flask-Login + bcrypt)
- Buy flow using Razorpay (test mode)
- Stores users & orders in SQLite (database.db)
- Change Razorpay keys below before going live
"""

from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
import razorpay
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

app = Flask(__name__, static_folder="static", template_folder="templates")
# Read SECRET_KEY from environment, using the hardcoded value only as a fallback for local dev
app.secret_key = os.environ.get("SECRET_KEY", "A_FALLBACK_KEY_ONLY_FOR_LOCAL_DEV")
# ...
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# ---------- RAZORPAY KEYS (CHANGE HERE) ----------
# Use test keys while developing. Replace with live keys when you go live.
RAZORPAY_KEY_ID = "rzp_test_xxx"        # <-- replace with your Razorpay Key ID (test)
RAZORPAY_KEY_SECRET = "rzp_test_secret" # <-- replace with your Razorpay Secret (test)
razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
# -------------------------------------------------

DB_PATH = "database.db"


# ---------- DATABASE HELPERS ----------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Users table
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)
    # Orders table
    c.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        game TEXT,
        payment_id TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)
    conn.commit()
    conn.close()

def query_db(query, args=(), one=False):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(query, args)
    r = c.fetchall()
    conn.commit()
    conn.close()
    return (r[0] if r else None) if one else r

init_db()
# -------------------------------------


# ---------- Flask-Login user class ----------
class User(UserMixin):
    def __init__(self, id, name, email, password):
        self.id = id
        self.name = name
        self.email = email
        self.password = password

@login_manager.user_loader
def load_user(user_id):
    row = query_db("SELECT id, name, email, password FROM users WHERE id=?", (user_id,), one=True)
    if row:
        return User(*row)
    return None
# ------------------------------------------


# ---------- ROUTES ----------
@app.route("/")
def home():
    # Hardcoded games list (you can store games in DB later)
    games = [
        {"id": 1, "title": "Space Blaster", "price": 199},
        {"id": 2, "title": "Car Racer", "price": 299},
        {"id": 3, "title": "Jungle Adventure", "price": 249},
    ]
    return render_template("index.html", games=games, user=current_user)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name").strip()
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")
        hashed = bcrypt.generate_password_hash(password).decode("utf-8")
        try:
            query_db("INSERT INTO users (name, email, password) VALUES (?,?,?)", (name, email, hashed))
            flash("Account created. Please login.", "success")
            return redirect(url_for("login"))
        except Exception as e:
            flash("Email already exists or error creating account.", "error")
            return redirect(url_for("signup"))
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")
        row = query_db("SELECT id, name, email, password FROM users WHERE email=?", (email,), one=True)
        if row and bcrypt.check_password_hash(row[3], password):
            user = User(*row)
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("home"))
        flash("Invalid credentials.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))


@app.route("/buy/<int:game_id>")
@login_required
def buy(game_id):
    # Look up game (here static mapping; replace with DB lookup if desired)
    games = {
        1: {"title": "Space Blaster", "price": 199},
        2: {"title": "Car Racer", "price": 299},
        3: {"title": "Jungle Adventure", "price": 249},
    }
    game = games.get(game_id)
    if not game:
        return "Game not found", 404

    # Create Razorpay order (amount in paise)
    amount_paise = game["price"] * 100
    order = razorpay_client.order.create(dict(amount=amount_paise, currency="INR", payment_capture="1"))

    # Pass order to template (order['id'], order['amount'])
    return render_template("game.html", game=game, order=order, razorpay_key=RAZORPAY_KEY_ID, user=current_user)


@app.route("/success", methods=["POST"])
@login_required
def success():
    # This endpoint is called by the browser after Razorpay success handler returns payment id
    payment_id = request.form.get("razorpay_payment_id")
    game = request.form.get("game")
    # Save order
    query_db("INSERT INTO orders (user_id, game, payment_id) VALUES (?,?,?)",
             (current_user.id, game, payment_id))
    return render_template("success.html", name=current_user.name, game=game, payment_id=payment_id)


@app.route("/admin")
def admin():
    # ADMIN view (no auth here — add protection in production)
    users = query_db("SELECT id, name, email FROM users")
    orders = query_db("SELECT o.id, u.email, o.game, o.payment_id FROM orders o LEFT JOIN users u ON o.user_id = u.id")
    return render_template("admin.html", users=users, orders=orders)

# -------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
