import os
import re
import sqlite3
import tempfile
from datetime import date, datetime
from functools import wraps

import joblib
import pandas as pd
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

# DB_TYPE=oracle (default) is the real project database (Oracle 19c).
# DB_TYPE=sqlite is only used for the free live demo on a hosting platform.
DB_TYPE = os.getenv("DB_TYPE", "oracle").lower()

if DB_TYPE == "oracle":
    import oracledb

    DBIntegrityError = oracledb.IntegrityError
else:
    DBIntegrityError = sqlite3.IntegrityError

BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
MODEL_FOLDER = os.path.join(BASE_FOLDER, "..", "model")
DATABASE_FOLDER = os.path.join(BASE_FOLDER, "..", "database")
SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "disease_prediction.db"))

model = joblib.load(os.path.join(MODEL_FOLDER, "disease_model.pkl"))
symptom_columns = joblib.load(os.path.join(MODEL_FOLDER, "symptom_columns.pkl"))


# ---------------------------------------------------------------------------
# Database layer
# ---------------------------------------------------------------------------
def _to_datetime(value):
    return datetime.fromisoformat(value.decode())


sqlite3.register_converter("DATE", _to_datetime)
sqlite3.register_converter("TIMESTAMP", _to_datetime)
sqlite3.register_adapter(datetime, lambda value: value.isoformat(sep=" "))
sqlite3.register_adapter(date, lambda value: value.isoformat())


def translate_sql(sql):
    """Turn the Oracle style SQL used in this project into SQLite SQL."""
    sql = re.sub(r":(\d+)", "?", sql)
    sql = re.sub(r"\s+FROM\s+dual", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"FETCH\s+FIRST\s+(\d+)\s+ROWS\s+ONLY", r"LIMIT \1", sql, flags=re.IGNORECASE)
    sql = sql.replace(
        "fn_doctor_appointment_count(d.doctor_id)",
        "(SELECT COUNT(*) FROM appointments WHERE doctor_id = d.doctor_id "
        "AND status IN ('PENDING', 'APPROVED'))",
    )
    return sql


class SQLiteCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=None):
        self._cursor.execute(translate_sql(sql), params or [])
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def close(self):
        self._cursor.close()


class SQLiteConnection:
    def __init__(self, connection):
        self._connection = connection

    def cursor(self):
        return SQLiteCursor(self._connection.cursor())

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def get_connection():
    if DB_TYPE == "oracle":
        return oracledb.connect(
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            dsn=os.getenv("DB_DSN"),
        )
    connection = sqlite3.connect(SQLITE_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    connection.execute("PRAGMA foreign_keys = ON")
    return SQLiteConnection(connection)


def init_sqlite():
    """Create the demo database from the SQL files the first time the app starts."""
    connection = sqlite3.connect(SQLITE_PATH)
    cursor = connection.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'patients'")
    if cursor.fetchone() is None:
        for file_name in ("sqlite_schema.sql", "sqlite_seed.sql"):
            with open(os.path.join(DATABASE_FOLDER, file_name), encoding="utf-8") as sql_file:
                connection.executescript(sql_file.read())
    admin_username = os.getenv("ADMIN_USERNAME")
    admin_password = os.getenv("ADMIN_PASSWORD")
    if admin_username and admin_password:
        cursor.execute("SELECT COUNT(*) FROM admins WHERE username = ?", [admin_username])
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                [admin_username, generate_password_hash(admin_password)],
            )
    connection.commit()
    connection.close()


if DB_TYPE == "sqlite":
    init_sqlite()


# ---------------------------------------------------------------------------
# Login helpers
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "patient_id" not in session:
            flash("Please login first", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "admin_id" not in session:
            flash("Please login as admin first", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def expand_days(text):
    """Turn 'Mon-Fri' or 'Mon, Wed' into a set of weekday numbers (Mon = 0)."""
    days = set()
    if not text:
        return days
    for part in re.split(r"[,/&]", text):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = [p.strip()[:3].title() for p in part.split("-", 1)]
            if start in DAY_NAMES and end in DAY_NAMES:
                i, j = DAY_NAMES.index(start), DAY_NAMES.index(end)
                while True:
                    days.add(i)
                    if i == j:
                        break
                    i = (i + 1) % 7
        else:
            name = part[:3].title()
            if name in DAY_NAMES:
                days.add(DAY_NAMES.index(name))
    return days


def check_booking_date(appointment_date, available_days_text):
    """Return an error message if the date cannot be booked, otherwise None."""
    if appointment_date.date() < date.today():
        return "You cannot book a date in the past"
    available = expand_days(available_days_text)
    if available and appointment_date.weekday() not in available:
        return "This doctor is available only on " + available_days_text
    return None


# ---------------------------------------------------------------------------
# Patient side
# ---------------------------------------------------------------------------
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
        except DBIntegrityError:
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
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT d.full_name, a.appointment_date, a.status
           FROM appointments a
           JOIN doctors d ON d.doctor_id = a.doctor_id
           WHERE a.patient_id = :1
           ORDER BY a.appointment_date DESC, a.appointment_id DESC
           FETCH FIRST 3 ROWS ONLY""",
        [session["patient_id"]],
    )
    recent_appointments = cursor.fetchall()
    cursor.execute(
        """SELECT p.predicted_at, dis.disease_name, p.confidence
           FROM predictions p
           JOIN diseases dis ON dis.disease_id = p.disease_id
           WHERE p.patient_id = :1
           ORDER BY p.predicted_at DESC, p.prediction_id DESC
           FETCH FIRST 3 ROWS ONLY""",
        [session["patient_id"]],
    )
    recent_predictions = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template(
        "dashboard.html",
        recent_appointments=recent_appointments,
        recent_predictions=recent_predictions,
    )


@app.route("/symptom-checker", methods=["GET", "POST"])
@login_required
def symptom_checker():
    results = []
    selected = []
    if request.method == "POST":
        selected = request.form.getlist("symptoms")
        if not selected:
            flash("Please select at least one symptom", "warning")
        else:
            row = {column: (1 if column in selected else 0) for column in symptom_columns}
            sample = pd.DataFrame([row])
            probabilities = model.predict_proba(sample)[0]
            top_indexes = probabilities.argsort()[::-1][:3]

            connection = get_connection()
            cursor = connection.cursor()
            for position, index in enumerate(top_indexes):
                disease_name = str(model.classes_[index])
                confidence = round(float(probabilities[index]) * 100, 2)
                cursor.execute(
                    """SELECT d.disease_id, d.description, s.spec_name, s.spec_id
                       FROM diseases d
                       LEFT JOIN specializations s ON s.spec_id = d.spec_id
                       WHERE d.disease_name = :1""",
                    [disease_name],
                )
                info = cursor.fetchone()
                if info is None:
                    continue
                results.append({
                    "name": disease_name,
                    "confidence": confidence,
                    "description": info[1],
                    "specialist": info[2],
                    "spec_id": info[3],
                })
                if position == 0:
                    cursor.execute(
                        "INSERT INTO predictions (patient_id, disease_id, confidence) VALUES (:1, :2, :3)",
                        [session["patient_id"], info[0], confidence],
                    )
            connection.commit()
            cursor.close()
            connection.close()
    return render_template(
        "symptom_checker.html",
        symptoms=symptom_columns,
        selected=selected,
        results=results,
    )


@app.route("/doctors")
@login_required
def doctors():
    spec_id = request.args.get("spec", "")
    day = request.args.get("day", "")
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT spec_id, spec_name FROM specializations ORDER BY spec_name")
    specializations = cursor.fetchall()

    query = """SELECT d.doctor_id, d.full_name, s.spec_name, d.available_days, d.fee,
                      (SELECT ROUND(AVG(f.rating), 1) FROM feedback f WHERE f.doctor_id = d.doctor_id),
                      (SELECT COUNT(*) FROM feedback f WHERE f.doctor_id = d.doctor_id)
               FROM doctors d
               JOIN specializations s ON s.spec_id = d.spec_id"""
    params = []
    if spec_id.isdigit():
        query += " WHERE d.spec_id = :1"
        params.append(int(spec_id))
    query += " ORDER BY d.full_name"
    cursor.execute(query, params)
    doctor_list = cursor.fetchall()
    cursor.close()
    connection.close()

    if day.isdigit() and int(day) < 7:
        doctor_list = [
            row for row in doctor_list
            if not expand_days(row[3]) or int(day) in expand_days(row[3])
        ]
    return render_template(
        "doctors.html",
        doctors=doctor_list,
        specializations=specializations,
        selected_spec=spec_id,
        days=list(enumerate(DAY_NAMES)),
        selected_day=day,
    )


@app.route("/book/<int:doctor_id>", methods=["GET", "POST"])
@login_required
def book(doctor_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT d.doctor_id, d.full_name, s.spec_name, d.available_days, d.fee
           FROM doctors d
           JOIN specializations s ON s.spec_id = d.spec_id
           WHERE d.doctor_id = :1""",
        [doctor_id],
    )
    doctor = cursor.fetchone()
    if doctor is None:
        cursor.close()
        connection.close()
        flash("Doctor not found", "danger")
        return redirect(url_for("doctors"))

    if request.method == "POST":
        try:
            appointment_date = datetime.strptime(request.form["appointment_date"], "%Y-%m-%d")
        except ValueError:
            flash("Please choose a valid date", "danger")
        else:
            error = check_booking_date(appointment_date, doctor[3])
            if error:
                flash(error, "danger")
            else:
                cursor.execute(
                    """SELECT COUNT(*) FROM appointments
                       WHERE patient_id = :1 AND doctor_id = :2 AND appointment_date = :3
                       AND status IN ('PENDING', 'APPROVED')""",
                    [session["patient_id"], doctor_id, appointment_date],
                )
                if cursor.fetchone()[0] > 0:
                    flash("You already have an appointment with this doctor on that date", "warning")
                else:
                    cursor.execute(
                        "INSERT INTO appointments (patient_id, doctor_id, appointment_date) VALUES (:1, :2, :3)",
                        [session["patient_id"], doctor_id, appointment_date],
                    )
                    connection.commit()
                    cursor.close()
                    connection.close()
                    flash("Appointment booked. Waiting for approval.", "success")
                    return redirect(url_for("appointments"))

    cursor.close()
    connection.close()
    return render_template("book.html", doctor=doctor, today=date.today().isoformat())


@app.route("/appointments")
@login_required
def appointments():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT a.appointment_id, d.full_name, s.spec_name, a.appointment_date, a.status, f.rating
           FROM appointments a
           JOIN doctors d ON d.doctor_id = a.doctor_id
           JOIN specializations s ON s.spec_id = d.spec_id
           LEFT JOIN feedback f ON f.appointment_id = a.appointment_id
           WHERE a.patient_id = :1
           ORDER BY a.appointment_date DESC, a.appointment_id DESC""",
        [session["patient_id"]],
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()
    appointment_list = [
        {
            "id": r[0],
            "doctor": r[1],
            "specialization": r[2],
            "date": r[3],
            "status": r[4],
            "rating": r[5],
        }
        for r in rows
    ]
    return render_template("appointments.html", appointments=appointment_list)


@app.route("/appointments/cancel/<int:appointment_id>", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """UPDATE appointments SET status = 'CANCELLED'
           WHERE appointment_id = :1 AND patient_id = :2
           AND status IN ('PENDING', 'APPROVED')""",
        [appointment_id, session["patient_id"]],
    )
    connection.commit()
    cursor.close()
    connection.close()
    flash("Appointment cancelled", "info")
    return redirect(url_for("appointments"))


@app.route("/feedback/<int:appointment_id>", methods=["GET", "POST"])
@login_required
def feedback(appointment_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT a.appointment_id, a.doctor_id, d.full_name, a.appointment_date, a.status
           FROM appointments a
           JOIN doctors d ON d.doctor_id = a.doctor_id
           WHERE a.appointment_id = :1 AND a.patient_id = :2""",
        [appointment_id, session["patient_id"]],
    )
    appointment = cursor.fetchone()
    if appointment is None or appointment[4] != "APPROVED":
        cursor.close()
        connection.close()
        flash("Feedback can only be given for your approved appointments", "warning")
        return redirect(url_for("appointments"))

    cursor.execute("SELECT COUNT(*) FROM feedback WHERE appointment_id = :1", [appointment_id])
    if cursor.fetchone()[0] > 0:
        cursor.close()
        connection.close()
        flash("You have already given feedback for this appointment", "info")
        return redirect(url_for("appointments"))

    if request.method == "POST":
        rating = request.form.get("rating", "")
        feedback_text = request.form.get("feedback_text", "").strip() or None
        if not rating.isdigit() or not 1 <= int(rating) <= 5:
            flash("Please choose a rating from 1 to 5", "danger")
        elif feedback_text and len(feedback_text) > 300:
            flash("Feedback must be 300 characters or less", "danger")
        else:
            try:
                cursor.execute(
                    """INSERT INTO feedback (appointment_id, patient_id, doctor_id, rating, feedback_text)
                       VALUES (:1, :2, :3, :4, :5)""",
                    [appointment_id, session["patient_id"], appointment[1], int(rating), feedback_text],
                )
                connection.commit()
                cursor.close()
                connection.close()
                flash("Thank you for your feedback", "success")
                return redirect(url_for("appointments"))
            except DBIntegrityError:
                connection.rollback()
                flash("You have already given feedback for this appointment", "info")

    cursor.close()
    connection.close()
    return render_template("feedback_form.html", appointment=appointment)


@app.route("/history")
@login_required
def history():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT p.predicted_at, d.disease_name, p.confidence, s.spec_name
           FROM predictions p
           JOIN diseases d ON d.disease_id = p.disease_id
           LEFT JOIN specializations s ON s.spec_id = d.spec_id
           WHERE p.patient_id = :1
           ORDER BY p.predicted_at DESC, p.prediction_id DESC""",
        [session["patient_id"]],
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("history.html", predictions=rows)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    connection = get_connection()
    cursor = connection.cursor()

    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        phone = request.form["phone"].strip()
        gender = request.form["gender"] or None
        if gender not in (None, "Male", "Female", "Other"):
            gender = None
        dob_text = request.form["date_of_birth"]
        date_of_birth = None
        valid = True
        if dob_text:
            try:
                date_of_birth = datetime.strptime(dob_text, "%Y-%m-%d")
                if date_of_birth.date() > date.today():
                    flash("Date of birth cannot be in the future", "danger")
                    valid = False
            except ValueError:
                flash("Please enter a valid date of birth", "danger")
                valid = False
        if not full_name:
            flash("Name cannot be empty", "danger")
            valid = False
        if valid:
            cursor.execute(
                """UPDATE patients SET full_name = :1, phone = :2, gender = :3, date_of_birth = :4
                   WHERE patient_id = :5""",
                [full_name, phone, gender, date_of_birth, session["patient_id"]],
            )
            connection.commit()
            session["name"] = full_name
            flash("Profile updated", "success")

    cursor.execute(
        "SELECT full_name, email, phone, gender, date_of_birth FROM patients WHERE patient_id = :1",
        [session["patient_id"]],
    )
    patient = cursor.fetchone()
    cursor.close()
    connection.close()
    return render_template("profile.html", patient=patient)


@app.route("/appointments/<int:appointment_id>/reschedule", methods=["GET", "POST"])
@login_required
def reschedule_appointment(appointment_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT a.appointment_id, a.doctor_id, d.full_name, d.available_days,
                  a.appointment_date, a.status
           FROM appointments a
           JOIN doctors d ON d.doctor_id = a.doctor_id
           WHERE a.appointment_id = :1 AND a.patient_id = :2""",
        [appointment_id, session["patient_id"]],
    )
    appointment = cursor.fetchone()
    if appointment is None or appointment[5] not in ("PENDING", "APPROVED"):
        cursor.close()
        connection.close()
        flash("Only pending or approved appointments can be rescheduled", "warning")
        return redirect(url_for("appointments"))

    cursor.execute("SELECT COUNT(*) FROM feedback WHERE appointment_id = :1", [appointment_id])
    if cursor.fetchone()[0] > 0:
        cursor.close()
        connection.close()
        flash("This appointment already has feedback, so it cannot be rescheduled", "warning")
        return redirect(url_for("appointments"))

    if request.method == "POST":
        try:
            new_date = datetime.strptime(request.form["appointment_date"], "%Y-%m-%d")
        except ValueError:
            flash("Please choose a valid date", "danger")
        else:
            error = check_booking_date(new_date, appointment[3])
            if error:
                flash(error, "danger")
            else:
                cursor.execute(
                    """SELECT COUNT(*) FROM appointments
                       WHERE patient_id = :1 AND doctor_id = :2 AND appointment_date = :3
                       AND status IN ('PENDING', 'APPROVED') AND appointment_id <> :4""",
                    [session["patient_id"], appointment[1], new_date, appointment_id],
                )
                if cursor.fetchone()[0] > 0:
                    flash("You already have an appointment with this doctor on that date", "warning")
                else:
                    if appointment[5] == "APPROVED":
                        cursor.execute(
                            """UPDATE appointments SET appointment_date = :1, status = 'PENDING'
                               WHERE appointment_id = :2 AND patient_id = :3""",
                            [new_date, appointment_id, session["patient_id"]],
                        )
                    else:
                        cursor.execute(
                            """UPDATE appointments SET appointment_date = :1
                               WHERE appointment_id = :2 AND patient_id = :3""",
                            [new_date, appointment_id, session["patient_id"]],
                        )
                    connection.commit()
                    cursor.close()
                    connection.close()
                    flash("Appointment rescheduled. It needs approval again.", "success")
                    return redirect(url_for("appointments"))

    cursor.close()
    connection.close()
    return render_template(
        "reschedule_form.html", appointment=appointment, today=date.today().isoformat()
    )


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form["current_password"]
        new = request.form["new_password"]
        confirm = request.form["confirm_password"]
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT password_hash FROM patients WHERE patient_id = :1", [session["patient_id"]]
        )
        row = cursor.fetchone()
        if not row or not check_password_hash(row[0], current):
            flash("Current password is wrong", "danger")
        elif len(new) < 6:
            flash("New password must be at least 6 characters", "danger")
        elif new != confirm:
            flash("New password and confirmation do not match", "danger")
        else:
            cursor.execute(
                "UPDATE patients SET password_hash = :1 WHERE patient_id = :2",
                [generate_password_hash(new), session["patient_id"]],
            )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Password changed successfully", "success")
            return redirect(url_for("profile"))
        cursor.close()
        connection.close()
    return render_template("change_password.html")


# ---------------------------------------------------------------------------
# Admin side
# ---------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT admin_id, username, password_hash FROM admins WHERE username = :1",
            [username],
        )
        row = cursor.fetchone()
        cursor.close()
        connection.close()
        if row and check_password_hash(row[2], password):
            session.clear()
            session["admin_id"] = row[0]
            session["admin_name"] = row[1]
            return redirect(url_for("admin_dashboard"))
        flash("Wrong username or password", "danger")
    return render_template("admin_login.html")


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT (SELECT COUNT(*) FROM patients),
                  (SELECT COUNT(*) FROM doctors),
                  (SELECT COUNT(*) FROM appointments),
                  (SELECT COUNT(*) FROM appointments WHERE status = 'PENDING'),
                  (SELECT COUNT(*) FROM predictions)
           FROM dual"""
    )
    counts = cursor.fetchone()
    cursor.execute(
        """SELECT d.disease_name, COUNT(*)
           FROM predictions p
           JOIN diseases d ON d.disease_id = p.disease_id
           GROUP BY d.disease_name
           ORDER BY COUNT(*) DESC
           FETCH FIRST 5 ROWS ONLY"""
    )
    top_diseases = cursor.fetchall()
    cursor.execute(
        "SELECT status, COUNT(*) FROM appointments GROUP BY status ORDER BY COUNT(*) DESC"
    )
    by_status = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template(
        "admin_dashboard.html", counts=counts, top_diseases=top_diseases, by_status=by_status
    )


@app.route("/admin/users")
@admin_required
def admin_users():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT patient_id, full_name, email, phone, status, created_at
           FROM patients ORDER BY patient_id"""
    )
    patients = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_users.html", patients=patients)


@app.route("/admin/users/<int:patient_id>/toggle", methods=["POST"])
@admin_required
def admin_toggle_user(patient_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """UPDATE patients
           SET status = CASE WHEN status = 'ACTIVE' THEN 'BLOCKED' ELSE 'ACTIVE' END
           WHERE patient_id = :1""",
        [patient_id],
    )
    connection.commit()
    cursor.close()
    connection.close()
    flash("User status updated", "info")
    return redirect(url_for("admin_users"))


@app.route("/admin/appointments")
@admin_required
def admin_appointments():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT a.appointment_id, p.full_name, d.full_name, a.appointment_date, a.status
           FROM appointments a
           JOIN patients p ON p.patient_id = a.patient_id
           JOIN doctors d ON d.doctor_id = a.doctor_id
           ORDER BY CASE WHEN a.status = 'PENDING' THEN 0 ELSE 1 END,
                    a.appointment_date, a.appointment_id"""
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()
    appointment_list = [
        {"id": r[0], "patient": r[1], "doctor": r[2], "date": r[3], "status": r[4]}
        for r in rows
    ]
    return render_template("admin_appointments.html", appointments=appointment_list)


@app.route("/admin/appointments/<int:appointment_id>/<action>", methods=["POST"])
@admin_required
def admin_update_appointment(appointment_id, action):
    new_status = {"approve": "APPROVED", "reject": "REJECTED"}.get(action)
    if new_status is None:
        flash("Invalid action", "danger")
        return redirect(url_for("admin_appointments"))
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE appointments SET status = :1 WHERE appointment_id = :2 AND status = 'PENDING'",
        [new_status, appointment_id],
    )
    connection.commit()
    cursor.close()
    connection.close()
    flash("Appointment " + new_status.lower(), "success")
    return redirect(url_for("admin_appointments"))


def parse_doctor_form():
    full_name = request.form["full_name"].strip()
    spec_id = request.form["spec_id"]
    phone = request.form["phone"].strip() or None
    email = request.form["email"].strip() or None
    available_days = request.form["available_days"].strip() or None
    fee_text = request.form["fee"].strip()
    if not full_name or not spec_id.isdigit():
        return None, "Name and specialization are required"
    fee = None
    if fee_text:
        try:
            fee = float(fee_text)
        except ValueError:
            return None, "Fee must be a number"
        if fee < 0:
            return None, "Fee cannot be negative"
    return [full_name, int(spec_id), phone, email, available_days, fee], None


@app.route("/admin/doctors")
@admin_required
def admin_doctors():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT d.doctor_id, d.full_name, s.spec_name, d.phone, d.email,
                  d.available_days, d.fee, fn_doctor_appointment_count(d.doctor_id)
           FROM doctors d
           JOIN specializations s ON s.spec_id = d.spec_id
           ORDER BY d.doctor_id"""
    )
    doctor_list = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_doctors.html", doctors=doctor_list)


@app.route("/admin/doctors/add", methods=["GET", "POST"])
@admin_required
def admin_add_doctor():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT spec_id, spec_name FROM specializations ORDER BY spec_name")
    specializations = cursor.fetchall()

    if request.method == "POST":
        values, error = parse_doctor_form()
        if error:
            flash(error, "danger")
        else:
            try:
                cursor.execute(
                    """INSERT INTO doctors (full_name, spec_id, phone, email, available_days, fee)
                       VALUES (:1, :2, :3, :4, :5, :6)""",
                    values,
                )
                connection.commit()
                cursor.close()
                connection.close()
                flash("Doctor added", "success")
                return redirect(url_for("admin_doctors"))
            except DBIntegrityError:
                connection.rollback()
                flash("A doctor with this email already exists", "danger")

    cursor.close()
    connection.close()
    return render_template(
        "admin_doctor_form.html", doctor=None, specializations=specializations, title="Add Doctor"
    )


@app.route("/admin/doctors/<int:doctor_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_doctor(doctor_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT spec_id, spec_name FROM specializations ORDER BY spec_name")
    specializations = cursor.fetchall()

    if request.method == "POST":
        values, error = parse_doctor_form()
        if error:
            flash(error, "danger")
        else:
            try:
                cursor.execute(
                    """UPDATE doctors
                       SET full_name = :1, spec_id = :2, phone = :3, email = :4,
                           available_days = :5, fee = :6
                       WHERE doctor_id = :7""",
                    values + [doctor_id],
                )
                connection.commit()
                cursor.close()
                connection.close()
                flash("Doctor updated", "success")
                return redirect(url_for("admin_doctors"))
            except DBIntegrityError:
                connection.rollback()
                flash("A doctor with this email already exists", "danger")

    cursor.execute(
        """SELECT full_name, spec_id, phone, email, available_days, fee
           FROM doctors WHERE doctor_id = :1""",
        [doctor_id],
    )
    doctor = cursor.fetchone()
    cursor.close()
    connection.close()
    if doctor is None:
        flash("Doctor not found", "danger")
        return redirect(url_for("admin_doctors"))
    return render_template(
        "admin_doctor_form.html", doctor=doctor, specializations=specializations, title="Edit Doctor"
    )


@app.route("/admin/doctors/<int:doctor_id>/delete", methods=["POST"])
@admin_required
def admin_delete_doctor(doctor_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM doctors WHERE doctor_id = :1", [doctor_id])
        connection.commit()
        flash("Doctor deleted", "info")
    except DBIntegrityError:
        connection.rollback()
        flash("This doctor has appointments, so he/she cannot be deleted", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_doctors"))


@app.route("/admin/reports")
@admin_required
def admin_reports():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT status, COUNT(*) FROM appointments GROUP BY status ORDER BY COUNT(*) DESC"
    )
    by_status = cursor.fetchall()

    cursor.execute(
        """SELECT doctor_name, COUNT(*)
           FROM v_appointment_summary
           GROUP BY doctor_name
           ORDER BY COUNT(*) DESC, doctor_name"""
    )
    by_doctor = cursor.fetchall()

    cursor.execute(
        """SELECT d.disease_name, COUNT(*), ROUND(AVG(p.confidence), 2)
           FROM predictions p
           JOIN diseases d ON d.disease_id = p.disease_id
           GROUP BY d.disease_name
           ORDER BY COUNT(*) DESC"""
    )
    by_disease = cursor.fetchall()

    cursor.execute(
        "SELECT log_time, action FROM activity_logs ORDER BY log_id DESC FETCH FIRST 20 ROWS ONLY"
    )
    logs = cursor.fetchall()

    cursor.close()
    connection.close()
    return render_template(
        "admin_reports.html",
        by_status=by_status,
        by_doctor=by_doctor,
        by_disease=by_disease,
        logs=logs,
    )


@app.route("/admin/feedback")
@admin_required
def admin_feedback():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT f.created_at, p.full_name, d.full_name, f.rating, f.feedback_text
           FROM feedback f
           JOIN patients p ON p.patient_id = f.patient_id
           JOIN doctors d ON d.doctor_id = f.doctor_id
           ORDER BY f.feedback_id DESC"""
    )
    feedback_list = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_feedback.html", feedback_list=feedback_list)


def parse_disease_form():
    name = request.form["disease_name"].strip()
    description = request.form["description"].strip() or None
    spec_id = request.form["spec_id"]
    if not name:
        return None, "Disease name is required"
    if description and len(description) > 500:
        return None, "Description must be 500 characters or less"
    return [name, description, int(spec_id) if spec_id.isdigit() else None], None


@app.route("/admin/diseases")
@admin_required
def admin_diseases():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """SELECT d.disease_id, d.disease_name, d.description, s.spec_name,
                  COUNT(ds.symptom_id)
           FROM diseases d
           LEFT JOIN specializations s ON s.spec_id = d.spec_id
           LEFT JOIN disease_symptoms ds ON ds.disease_id = d.disease_id
           GROUP BY d.disease_id, d.disease_name, d.description, s.spec_name
           ORDER BY d.disease_name"""
    )
    disease_list = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_diseases.html", diseases=disease_list)


@app.route("/admin/diseases/add", methods=["GET", "POST"])
@admin_required
def admin_add_disease():
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT spec_id, spec_name FROM specializations ORDER BY spec_name")
    specializations = cursor.fetchall()

    if request.method == "POST":
        values, error = parse_disease_form()
        if error:
            flash(error, "danger")
        else:
            try:
                cursor.execute(
                    "INSERT INTO diseases (disease_name, description, spec_id) VALUES (:1, :2, :3)",
                    values,
                )
                connection.commit()
                cursor.close()
                connection.close()
                flash("Disease added. Now choose its symptoms.", "success")
                return redirect(url_for("admin_diseases"))
            except DBIntegrityError:
                connection.rollback()
                flash("A disease with this name already exists", "danger")

    cursor.close()
    connection.close()
    return render_template(
        "admin_disease_form.html", disease=None, specializations=specializations, title="Add Disease"
    )


@app.route("/admin/diseases/<int:disease_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_disease(disease_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT spec_id, spec_name FROM specializations ORDER BY spec_name")
    specializations = cursor.fetchall()

    if request.method == "POST":
        values, error = parse_disease_form()
        if error:
            flash(error, "danger")
        else:
            try:
                cursor.execute(
                    """UPDATE diseases SET disease_name = :1, description = :2, spec_id = :3
                       WHERE disease_id = :4""",
                    values + [disease_id],
                )
                connection.commit()
                cursor.close()
                connection.close()
                flash("Disease updated", "success")
                return redirect(url_for("admin_diseases"))
            except DBIntegrityError:
                connection.rollback()
                flash("A disease with this name already exists", "danger")

    cursor.execute(
        "SELECT disease_name, description, spec_id FROM diseases WHERE disease_id = :1",
        [disease_id],
    )
    disease = cursor.fetchone()
    cursor.close()
    connection.close()
    if disease is None:
        flash("Disease not found", "danger")
        return redirect(url_for("admin_diseases"))
    return render_template(
        "admin_disease_form.html", disease=disease, specializations=specializations, title="Edit Disease"
    )


@app.route("/admin/diseases/<int:disease_id>/delete", methods=["POST"])
@admin_required
def admin_delete_disease(disease_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM disease_symptoms WHERE disease_id = :1", [disease_id])
        cursor.execute("DELETE FROM diseases WHERE disease_id = :1", [disease_id])
        connection.commit()
        flash("Disease deleted", "info")
    except DBIntegrityError:
        connection.rollback()
        flash("This disease already has patient predictions, so it cannot be deleted", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_diseases"))


@app.route("/admin/diseases/<int:disease_id>/symptoms", methods=["GET", "POST"])
@admin_required
def admin_disease_symptoms(disease_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("SELECT disease_name FROM diseases WHERE disease_id = :1", [disease_id])
    disease = cursor.fetchone()
    if disease is None:
        cursor.close()
        connection.close()
        flash("Disease not found", "danger")
        return redirect(url_for("admin_diseases"))

    if request.method == "POST":
        selected = [int(x) for x in request.form.getlist("symptom_ids") if x.isdigit()]
        try:
            cursor.execute("DELETE FROM disease_symptoms WHERE disease_id = :1", [disease_id])
            for symptom_id in selected:
                cursor.execute(
                    "INSERT INTO disease_symptoms (disease_id, symptom_id) VALUES (:1, :2)",
                    [disease_id, symptom_id],
                )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Symptoms updated", "success")
            return redirect(url_for("admin_diseases"))
        except DBIntegrityError:
            connection.rollback()
            flash("Invalid symptom selected", "danger")

    cursor.execute("SELECT symptom_id, symptom_name FROM symptoms ORDER BY symptom_name")
    symptoms = cursor.fetchall()
    cursor.execute("SELECT symptom_id FROM disease_symptoms WHERE disease_id = :1", [disease_id])
    mapped = {row[0] for row in cursor.fetchall()}
    cursor.close()
    connection.close()
    return render_template(
        "admin_disease_symptoms.html", disease_name=disease[0], symptoms=symptoms, mapped=mapped
    )


@app.route("/admin/symptoms", methods=["GET", "POST"])
@admin_required
def admin_symptoms():
    connection = get_connection()
    cursor = connection.cursor()

    if request.method == "POST":
        name = request.form["symptom_name"].strip()
        if not name or len(name) > 100:
            flash("Symptom name is required (max 100 characters)", "danger")
        else:
            try:
                cursor.execute("INSERT INTO symptoms (symptom_name) VALUES (:1)", [name])
                connection.commit()
                flash("Symptom added", "success")
            except DBIntegrityError:
                connection.rollback()
                flash("This symptom already exists", "danger")
        cursor.close()
        connection.close()
        return redirect(url_for("admin_symptoms"))

    cursor.execute(
        """SELECT s.symptom_id, s.symptom_name, COUNT(ds.disease_id)
           FROM symptoms s
           LEFT JOIN disease_symptoms ds ON ds.symptom_id = s.symptom_id
           GROUP BY s.symptom_id, s.symptom_name
           ORDER BY s.symptom_name"""
    )
    symptom_list = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_symptoms.html", symptoms=symptom_list)


@app.route("/admin/symptoms/<int:symptom_id>/delete", methods=["POST"])
@admin_required
def admin_delete_symptom(symptom_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM symptoms WHERE symptom_id = :1", [symptom_id])
        connection.commit()
        flash("Symptom deleted", "info")
    except DBIntegrityError:
        connection.rollback()
        flash("This symptom is linked to a disease. Remove it from the disease first.", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_symptoms"))


@app.route("/admin/users/<int:patient_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_user(patient_id):
    connection = get_connection()
    cursor = connection.cursor()

    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        phone = request.form["phone"].strip() or None
        gender = request.form["gender"] or None
        if gender not in (None, "Male", "Female", "Other"):
            gender = None
        dob_text = request.form["date_of_birth"]
        date_of_birth = None
        valid = True
        if not full_name:
            flash("Name cannot be empty", "danger")
            valid = False
        if dob_text:
            try:
                date_of_birth = datetime.strptime(dob_text, "%Y-%m-%d")
                if date_of_birth.date() > date.today():
                    flash("Date of birth cannot be in the future", "danger")
                    valid = False
            except ValueError:
                flash("Please enter a valid date of birth", "danger")
                valid = False
        if valid:
            cursor.execute(
                """UPDATE patients SET full_name = :1, phone = :2, gender = :3, date_of_birth = :4
                   WHERE patient_id = :5""",
                [full_name, phone, gender, date_of_birth, patient_id],
            )
            connection.commit()
            cursor.close()
            connection.close()
            flash("Patient updated", "success")
            return redirect(url_for("admin_users"))

    cursor.execute(
        "SELECT full_name, email, phone, gender, date_of_birth FROM patients WHERE patient_id = :1",
        [patient_id],
    )
    patient = cursor.fetchone()
    cursor.close()
    connection.close()
    if patient is None:
        flash("Patient not found", "danger")
        return redirect(url_for("admin_users"))
    return render_template("admin_user_form.html", patient=patient, patient_id=patient_id)


@app.route("/admin/users/<int:patient_id>/delete", methods=["POST"])
@admin_required
def admin_delete_user(patient_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM feedback WHERE patient_id = :1", [patient_id])
        cursor.execute("DELETE FROM appointments WHERE patient_id = :1", [patient_id])
        cursor.execute("DELETE FROM predictions WHERE patient_id = :1", [patient_id])
        cursor.execute("DELETE FROM patients WHERE patient_id = :1", [patient_id])
        connection.commit()
        flash("Patient and all of the patient's records were deleted", "info")
    except DBIntegrityError:
        connection.rollback()
        flash("This patient could not be deleted", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_users"))


@app.route("/admin/specializations", methods=["GET", "POST"])
@admin_required
def admin_specializations():
    connection = get_connection()
    cursor = connection.cursor()

    if request.method == "POST":
        name = request.form["spec_name"].strip()
        if not name or len(name) > 80:
            flash("Specialization name is required (max 80 characters)", "danger")
        else:
            try:
                cursor.execute("INSERT INTO specializations (spec_name) VALUES (:1)", [name])
                connection.commit()
                flash("Specialization added", "success")
            except DBIntegrityError:
                connection.rollback()
                flash("This specialization already exists", "danger")
        cursor.close()
        connection.close()
        return redirect(url_for("admin_specializations"))

    cursor.execute(
        """SELECT s.spec_id, s.spec_name,
                  (SELECT COUNT(*) FROM doctors d WHERE d.spec_id = s.spec_id),
                  (SELECT COUNT(*) FROM diseases x WHERE x.spec_id = s.spec_id)
           FROM specializations s
           ORDER BY s.spec_name"""
    )
    spec_list = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template("admin_specializations.html", specializations=spec_list)


@app.route("/admin/specializations/<int:spec_id>/edit", methods=["POST"])
@admin_required
def admin_edit_specialization(spec_id):
    name = request.form["spec_name"].strip()
    if not name or len(name) > 80:
        flash("Specialization name is required (max 80 characters)", "danger")
        return redirect(url_for("admin_specializations"))
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE specializations SET spec_name = :1 WHERE spec_id = :2", [name, spec_id]
        )
        connection.commit()
        flash("Specialization updated", "success")
    except DBIntegrityError:
        connection.rollback()
        flash("This specialization already exists", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_specializations"))


@app.route("/admin/specializations/<int:spec_id>/delete", methods=["POST"])
@admin_required
def admin_delete_specialization(spec_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM specializations WHERE spec_id = :1", [spec_id])
        connection.commit()
        flash("Specialization deleted", "info")
    except DBIntegrityError:
        connection.rollback()
        flash("This specialization is used by doctors or diseases, so it cannot be deleted", "danger")
    cursor.close()
    connection.close()
    return redirect(url_for("admin_specializations"))


if __name__ == "__main__":
    app.run(debug=True)
