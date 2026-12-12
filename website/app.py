import os
from functools import wraps

import oracledb
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")


def get_connection():
    return oracledb.connect(
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        dsn=os.getenv("DB_DSN"),
    )


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "patient_id" not in session:
            flash("Please login first", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form["full_name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password_hash = generate_password_hash(request.form["password"])
        try:
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO patients (full_name, email, password_hash, phone) VALUES (:1, :2, :3, :4)",
                [full_name, email, password_hash, phone],
            )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))
        except oracledb.IntegrityError:
            flash("This email is already registered", "danger")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT patient_id, full_name, password_hash, status FROM patients WHERE email = :1",
            [email],
        )
        row = cursor.fetchone()
        cursor.close()
        connection.close()
        if row and check_password_hash(row[2], password):
            if row[3] == "BLOCKED":
                flash("Your account is blocked. Please contact the admin.", "danger")
            else:
                session["patient_id"] = row[0]
                session["name"] = row[1]
                return redirect(url_for("dashboard"))
        else:
            flash("Wrong email or password", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


if __name__ == "__main__":
    app.run(debug=True)