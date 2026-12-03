from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date

app = Flask(__name__)
app.secret_key = "expense_tracker_secret_key"

DATABASE = "expenses.db"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            expense_type TEXT NOT NULL DEFAULT 'Expense',
            expense_date TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()

        try:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful! Please login.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("This email is already registered.")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    records = conn.execute(
        "SELECT * FROM expenses WHERE user_id = ? ORDER BY expense_date DESC",
        (session["user_id"],)
    ).fetchall()

    income = sum(item["amount"] for item in records if item["expense_type"] == "Income")
    expenses = sum(item["amount"] for item in records if item["expense_type"] == "Expense")
    balance = income - expenses

    conn.close()

    return render_template(
        "dashboard.html",
        income=income,
        expenses=expenses,
        balance=balance,
        recent=records[:5]
    )


@app.route("/expenses", methods=["GET", "POST"])
def expenses():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    if request.method == "POST":
        title = request.form["title"]
        category = request.form["category"]
        amount = float(request.form["amount"])
        expense_type = request.form["expense_type"]
        expense_date = request.form.get("expense_date") or date.today().isoformat()

        if amount <= 0:
            flash("Please enter an amount greater than zero.")
        else:
            conn.execute("""
                INSERT INTO expenses
                (user_id, title, category, amount, expense_type, expense_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session["user_id"], title, category,
                amount, expense_type, expense_date
            ))
            conn.commit()
            conn.close()
            flash("Transaction added successfully!")
            return redirect(url_for("expenses"))

    records = conn.execute(
        "SELECT * FROM expenses WHERE user_id = ? ORDER BY expense_date DESC",
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "expenses.html",
        records=records,
        today=date.today().isoformat()
    )


@app.route("/delete/<int:expense_id>", methods=["POST"])
def delete_expense(expense_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    conn.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, session["user_id"])
    )
    conn.commit()
    conn.close()

    flash("Transaction deleted successfully!")
    return redirect(url_for("expenses"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    create_tables()
    app.run(debug=True)