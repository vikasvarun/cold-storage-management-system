from flask import Flask, request, redirect, url_for, flash
from markupsafe import Markup
import sqlite3
import os
import random
import datetime

app = Flask(__name__)
app.secret_key = "coldstorage-secret"
DB_NAME = "coldstorage.db"

# --- Database Setup ---
def init_db():
    if not os.path.exists(DB_NAME):
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute('''CREATE TABLE food (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch TEXT,
            name TEXT,
            beverage TEXT,
            received DATE,
            expiry DATE,
            quantity INTEGER
        )''')
        c.execute('''CREATE TABLE temp (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_id INTEGER,
            record_time TIMESTAMP,
            temp REAL,
            humidity REAL,
            FOREIGN KEY(food_id) REFERENCES food(id)
        )''')
        c.execute('''CREATE TABLE sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_id INTEGER,
            sold_date TIMESTAMP,
            quantity INTEGER,
            price REAL,
            total REAL,
            FOREIGN KEY(food_id) REFERENCES food(id)
        )''')
        conn.commit()
        conn.close()
init_db()

# --- Utility Functions ---
def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def expiry_alerts():
    conn = get_conn()
    today = datetime.date.today()
    alerts = conn.execute("SELECT * FROM food WHERE expiry <= ?", (today + datetime.timedelta(days=7),)).fetchall()
    conn.close()
    return alerts

def live_price():
    return round(random.uniform(25, 250), 2)

# --- Routes ---
@app.route("/")
def dashboard():
    conn = get_conn()
    inventory = conn.execute("SELECT COUNT(*) AS total, SUM(quantity) AS total_qty FROM food").fetchone()
    alerts = expiry_alerts()
    recent_sales = conn.execute(
        "SELECT s.*, f.name FROM sales s JOIN food f ON s.food_id=f.id ORDER BY sold_date DESC LIMIT 4"
    ).fetchall()
    conn.close()
    return f'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Dashboard</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body {{ background: #f8f9fa; }}
.card {{ border-radius: 12px; box-shadow: 0px 4px 15px rgba(0,0,0,0.1); }}
h2 {{ margin-top:20px; margin-bottom:20px; text-align:center; color:#343a40; }}
table {{ background:#fff; border-radius:10px; }}
</style>
</head>
<body>
<div class="container py-4">
<h2>Cold Storage Dashboard</h2>
<div class="row my-3">
    <div class="col-md-5">
        <div class="card p-3">
            <h5>Inventory Stats</h5>
            <p>Total products: {inventory['total']}<br>Total quantity: {inventory['total_qty'] or 0}</p>
        </div>
    </div>
    <div class="col-md-7">
        <div class="card p-3">
            <h5>Alerts (Next 7 Days)</h5>
            {''.join(f"<li class='text-danger'>{a['name']} (expiring: {a['expiry']})</li>" for a in alerts) if alerts else '<p>No urgent expiry items.</p>'}
        </div>
    </div>
</div>
<div class="mb-3">
<a href="/add" class="btn btn-primary">Add Food</a>
<a href="/inventory" class="btn btn-secondary">View Inventory</a>
<a href="/sales" class="btn btn-success">Sales History</a>
</div>
<h4>Recent Sales</h4>
<table class="table table-sm">
<tr><th>Name</th><th>Qty</th><th>Price</th><th>Total</th></tr>
{''.join(f"<tr><td>{s['name']}</td><td>{s['quantity']}</td><td>₹{s['price']}</td><td>₹{s['total']}</td></tr>" for s in recent_sales)}
</table>
</div>
</body>
</html>
'''

@app.route("/add", methods=["GET","POST"])
def add_food():
    if request.method == "POST":
        batch = request.form["batch"]
        name = request.form["name"]
        beverage = request.form["beverage"]
        received = request.form["received"]
        expiry = request.form["expiry"]
        qty = request.form["quantity"]
        conn = get_conn()
        conn.execute(
            "INSERT INTO food (batch, name, beverage, received, expiry, quantity) VALUES (?, ?, ?, ?, ?, ?)",
            (batch, name, beverage, received, expiry, qty)
        )
        conn.commit()
        conn.close()
        flash("Food item added.")
        return redirect(url_for("dashboard"))
    return '''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Add Food</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body {{ background: #f8f9fa; }}
.form-container {{ max-width:600px; margin:50px auto; padding:30px; background:#fff; border-radius:12px; box-shadow:0px 4px 15px rgba(0,0,0,0.1); }}
.form-control {{ border-radius:8px; padding:10px; }}
.btn-primary {{ border-radius:8px; padding:10px 20px; }}
h2 {{ text-align:center; margin-bottom:25px; }}
</style>
</head>
<body>
<div class="form-container">
<h2>Add Food Item</h2>
<form method="post">
<input class="form-control mb-3" name="batch" placeholder="Batch" required>
<input class="form-control mb-3" name="name" placeholder="Name" required>
<input class="form-control mb-3" name="beverage" placeholder="Beverage">
<input class="form-control mb-3" type="date" name="received" placeholder="Received" required>
<input class="form-control mb-3" type="date" name="expiry" placeholder="Expiry" required>
<input class="form-control mb-3" type="number" name="quantity" placeholder="Quantity" required>
<div class="d-flex justify-content-between">
<button class="btn btn-primary" type="submit">Add</button>
<a class="btn btn-secondary" href="/">Cancel</a>
</div>
</form>
</div>
</body>
</html>
'''

@app.route("/inventory")
def inventory():
    conn = get_conn()
    items = conn.execute("SELECT * FROM food ORDER BY expiry ASC, name ASC").fetchall()
    conn.close()
    rows = ''.join(f"<tr><td>{i['batch']}</td><td>{i['name']}</td><td>{i['beverage']}</td><td>{i['received']}</td><td>{i['expiry']}</td><td>{i['quantity']}</td><td><a href='/sell/{i['id']}'>Sell</a> | <a href='/temperature/{i['id']}'>Temp</a></td></tr>" for i in items)
    return f'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Inventory</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style> body {{ background:#f8f9fa; }} table {{ background:#fff; border-radius:10px; }} </style>
</head>
<body>
<div class="container py-4">
<h2>Inventory</h2>
<table class="table table-striped">
<tr><th>Batch</th><th>Name</th><th>Beverage</th><th>Received</th><th>Expiry</th><th>Quantity</th><th>Actions</th></tr>
{rows}
</table>
<a class="btn btn-secondary" href="/">Back</a>
</div>
</body>
</html>
'''

@app.route("/sell/<int:food_id>", methods=["GET","POST"])
def sell(food_id):
    conn = get_conn()
    food = conn.execute("SELECT * FROM food WHERE id=?", (food_id,)).fetchone()
    if request.method == "POST":
        qty = int(request.form["quantity"])
        price = live_price()
        total = qty * price
        sold_date = datetime.datetime.now()
        conn.execute("INSERT INTO sales (food_id, sold_date, quantity, price, total) VALUES (?, ?, ?, ?, ?)",
                     (food_id, sold_date, qty, price, total))
        conn.execute("UPDATE food SET quantity = quantity - ? WHERE id=?", (qty, food_id))
        conn.commit()
        conn.close()
        flash(f"Sold {qty} units at ₹{price} each.")
        return redirect(url_for("dashboard"))
    conn.close()
    return f'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Sell Item</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body {{ background:#f8f9fa; }}
.form-container {{ max-width:400px; margin:50px auto; padding:30px; background:#fff; border-radius:12px; box-shadow:0px 4px 15px rgba(0,0,0,0.1); }}
h2 {{ text-align:center; margin-bottom:25px; }}
.form-control {{ border-radius:8px; padding:10px; }}
.btn-primary {{ border-radius:8px; padding:10px 20px; }}
</style>
</head>
<body>
<div class="form-container">
<h2>Sell {food['name']}</h2>
<form method="post">
<input class="form-control mb-3" type="number" name="quantity" placeholder="Quantity to sell" required>
<button class="btn btn-primary" type="submit">Sell @ Live Price</button>
<a class="btn btn-secondary mt-2" href="/inventory">Cancel</a>
</form>
</div>
</body>
</html>
'''

@app.route("/temperature/<int:food_id>", methods=["GET","POST"])
def temperature(food_id):
    conn = get_conn()
    food = conn.execute("SELECT * FROM food WHERE id=?", (food_id,)).fetchone()
    if request.method == "POST":
        temp = float(request.form["temp"])
        humidity = float(request.form["humidity"])
        now = datetime.datetime.now()
        conn.execute("INSERT INTO temp (food_id, record_time, temp, humidity) VALUES (?, ?, ?, ?)",
                     (food_id, now, temp, humidity))
        conn.commit()
        flash("Temperature logged.")
    logs = conn.execute("SELECT * FROM temp WHERE food_id=? ORDER BY record_time DESC LIMIT 5", (food_id,)).fetchall()
    conn.close()
    logs_html = ''.join(f"<tr><td>{l['record_time']}</td><td>{l['temp']}</td><td>{l['humidity']}</td></tr>" for l in logs)
    return f'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Temperature Log</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body {{ background:#f8f9fa; }}
.form-container {{ max-width:400px; margin:50px auto; padding:30px; background:#fff; border-radius:12px; box-shadow:0px 4px 15px rgba(0,0,0,0.1); }}
h2 {{ text-align:center; margin-bottom:25px; }}
.form-control {{ border-radius:8px; padding:10px; }}
.btn-primary {{ border-radius:8px; padding:10px 20px; }}
table {{ background:#fff; border-radius:10px; }}
</style>
</head>
<body>
<div class="form-container">
<h2>{food['name']} Temp Log</h2>
<form method="post">
<input class="form-control mb-3" type="number" step="0.1" name="temp" placeholder="Temperature (°C)" required>
<input class="form-control mb-3" type="number" step="0.1" name="humidity" placeholder="Humidity (%)" required>
<button class="btn btn-primary" type="submit">Log</button>
<a class="btn btn-secondary mt-2" href="/inventory">Cancel</a>
</form>
<h4 class="mt-4">Recent Records</h4>
<table class="table table-sm"><tr><th>Time</th><th>Temp</th><th>Humidity</th></tr>{logs_html}</table>
</div>
</body>
</html>
'''

@app.route("/sales")
def sales_history():
    conn = get_conn()
    sales = conn.execute("SELECT s.*, f.name FROM sales s JOIN food f ON s.food_id=f.id ORDER BY sold_date DESC LIMIT 50").fetchall()
    conn.close()
    rows = ''.join(f"<tr><td>{s['name']}</td><td>{s['quantity']}</td><td>₹{s['price']}</td><td>₹{s['total']}</td><td>{s['sold_date']}</td></tr>" for s in sales)
    return f'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Sales History</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
<style> body {{ background:#f8f9fa; }} table {{ background:#fff; border-radius:10px; }} </style>
</head>
<body>
<div class="container py-4">
<h2>Sales History</h2>
<table class="table table-striped">
<tr><th>Name</th><th>Quantity</th><th>Price</th><th>Total</th><th>Date</th></tr>
{rows}
</table>
<a class="btn btn-secondary" href="/">Back</a>
</div>
</body>
</html>
'''

if __name__ == "__main__":
    app.run(debug=True)
