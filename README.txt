Smart Disease Prediction & Appointment System
Course: Artificial Intelligence
SZABIST, Gharo Campus
50% Progress Submission - 21 December 2026

Group Members:
1. Sassie Sarwar (2312124)
2. Iqra (2312241)
3. Noor Fatima (2312236)

Instructor: Noor Mustafa Rajpar

Folders:
- database: Oracle 19c SQL scripts (01_create_tables.sql, 02_insert_data.sql, 03_views_triggers_procedures.sql). Run them in SQL*Plus or Oracle SQL Developer, not MySQL. The user needs privileges to create tables, views, triggers and procedures.
- model: generate_dataset.py, train_model.py, dataset.csv and the saved model files.
- website: Flask web application (app.py) and HTML templates.
- screenshots: proof of the work done in Week 1.
- slides: Week 1 progress slides.

Work done so far:
- Oracle 19c database with 9 tables, constraints and sample data.
- View (v_appointment_summary), trigger (trg_appointment_log), function (fn_doctor_appointment_count), procedure (sp_book_appointment) and an activity_logs table.
- Dataset generated from the database (700 rows). AI model trained: Decision Tree 92.86%, Naive Bayes 99.29%.
- Patient side: registration, login/logout, profile, symptom checker with AI prediction and confidence scores, specialist recommendation, doctor search, appointment booking and cancellation, prediction history.
- Admin side: admin login, dashboard with statistics, user block/unblock, appointment approve/reject, doctor add/edit/delete, reports and system activity logs.

Remaining work:
- Patient feedback and doctor ratings.
- Admin disease and symptom data management.

How to run the project:
1. Run the SQL scripts in the database folder in order, as the Oracle user that owns the tables.
2. Create a virtual environment and install the libraries:
   python -m venv venv
   venv\Scripts\activate
   pip install flask oracledb python-dotenv scikit-learn pandas joblib
3. In the website folder, copy .env.example to .env and fill in your database details.
4. Create an admin account: cd website, then python create_admin.py
5. Start the app: python app.py and open http://127.0.0.1:5000
6. Optional: retrain the model with python model/train_model.py

Note: predictions are only for guidance and awareness. They do not replace a real doctor's diagnosis.