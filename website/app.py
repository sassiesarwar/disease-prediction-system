from flask import Flask, render_template, request
from werkzeug.security import generate_password_hash
import oracledb

app = Flask(__name__)


def get_connection():
    return oracledb.connect(
        user="disease_user",
        password="Disease#2026",
        dsn="localhost:1521/orclpdb",
    )


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""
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
            message = "Registration successful"
        except oracledb.IntegrityError:
            message = "This email is already registered"
    return render_template("register.html", message=message)


if __name__ == "__main__":
    app.run(debug=True)