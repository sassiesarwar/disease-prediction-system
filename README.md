# Smart Disease Prediction & Appointment System

An AI-powered web application that predicts the most likely diseases from a patient's symptoms, recommends the right specialist and lets the patient book an appointment. Admins manage users, doctors, appointments, disease data, feedback and reports.

**Course:** Artificial Intelligence, SZABIST University, Gharo Campus
**Instructor:** Noor Mustafa Rajpar

**Group members**
1. Sassie Sarwar (2312124)
2. Iqra (2312241)
3. Noor Fatima (2312236)

- **Live demo:** https://sassiesarwar.pythonanywhere.com
- **GitHub repository:** https://github.com/sassiesarwar/disease-prediction-system

> Predictions are only for guidance and awareness. They do not replace a real doctor's diagnosis.

## What the project does

**Patient side:** register and login, profile, symptom checker with AI prediction (top 3 diseases with confidence scores and the recommended specialist), doctor search by specialization with ratings, appointment booking and cancellation, prediction history, and feedback/ratings for doctors after an approved appointment.

**Admin side:** admin login and dashboard with statistics, user block/unblock, doctor add/edit/delete, appointment approve/reject, disease and symptom data management (including which symptoms belong to which disease), patient feedback view, and reports with system activity logs.

## Tech stack and models

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5 |
| Backend | Python, Flask (served with Gunicorn) |
| AI / ML | scikit-learn, pandas, NumPy, joblib |
| Database | Oracle Database 19c (main project database), python-oracledb |
| Demo database | SQLite (only for the free live demo, see below) |

**Models:** a supervised classification model. A Decision Tree and a Bernoulli Naive Bayes classifier are trained on a symptom-to-disease dataset (700 rows) generated from the database mapping, and compared by accuracy (Decision Tree 92.86%, Naive Bayes 99.29%). The Naive Bayes model is saved (`model/disease_model.pkl`) and used by the app. Because the dataset is synthetic, the accuracy is higher than it would be on real hospital data.

## Database

The main database is **Oracle 19c**. Scripts in the `database` folder (run in this order, as the schema user, in SQL*Plus or SQL Developer):

1. `01_create_tables.sql` tables with primary keys, foreign keys and constraints (3NF)
2. `02_insert_data.sql` sample data
3. `03_views_triggers_procedures.sql` view `v_appointment_summary`, trigger `trg_appointment_log`, function `fn_doctor_appointment_count`, procedure `sp_book_appointment`, table `activity_logs`
4. `04_feedback.sql` feedback and ratings table

The schema user needs privileges to create tables, views, triggers and procedures.

`sqlite_schema.sql` and `sqlite_seed.sql` are the same schema for SQLite. They are used only by the live demo.

## How to run locally (Oracle 19c)

1. Run the four SQL scripts above.
2. Create a virtual environment and install the libraries:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. In the `website` folder, copy `.env.example` to `.env` and fill in your database details (`DB_USER`, `DB_PASSWORD`, `DB_DSN`, `SECRET_KEY`).
4. Create an admin account: `cd website` then `python create_admin.py`
5. Start the app: `python app.py` and open http://127.0.0.1:5000
6. Optional: retrain the model with `python model/train_model.py`

## Run the demo version (no Oracle needed)

Set `DB_TYPE=sqlite`, `SECRET_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD` as environment variables, then run `python website/app.py` (or `gunicorn --chdir website app:app`). The SQLite database is created automatically on the first start.

## Live deployment (PythonAnywhere)

- Build command: `pip install -r requirements.txt && python model/train_model.py`
- Start command: `gunicorn --chdir website app:app`
- Environment variables (set as platform secrets, never in GitHub): `DB_TYPE=sqlite`, `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `PYTHON_VERSION=3.12`

**Note about the live demo:** the free Oracle cloud database could not be created for this project, so the hosted demo runs on SQLite instead of Oracle 19c. On the free hosting plan the app sleeps after 15 minutes without visitors and its demo data (for example registered patients and bookings) is reset when it wakes up. The first page load after sleeping can take about a minute. The full project with Oracle 19c, the view, trigger, function and procedure runs locally as described above.

## Security

No passwords or keys are stored in the repository. Database credentials and the secret key are read from environment variables (`.env` locally, platform secrets when deployed). Passwords of patients and admins are stored as hashes.

## Folder structure

- `database/` SQL scripts (Oracle and SQLite)
- `model/` dataset, training scripts and the saved model
- `website/` Flask app (`app.py`), `create_admin.py` and HTML templates
- `requirements.txt` Python libraries
