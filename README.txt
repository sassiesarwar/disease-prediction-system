Smart Disease Prediction & Appointment System
Course: Artificial Intelligence
SZABIST, Gharo Campus
Week 1 Progress - 29 November 2026

Group Members:
1. Sassie Sarwar (2312124)
2. Iqra (2312241)
3. Noor Fatima (2312236)

Folders:
- database: Oracle 19c SQL scripts (01_create_tables.sql, 02_insert_data.sql). These scripts are for Oracle Database 19c. Run them in SQL*Plus or Oracle SQL Developer, not MySQL.
- model: generate_dataset.py, train_model.py, dataset.csv and the saved model files.
- screenshots: proof of the work done this week.
- slides: Week1_Slides.pptx
- code: website pages (Flask), planned for Week 2.

Work done in Week 1:
- Oracle 19c database with 9 tables, constraints and sample data.
- Dataset generated from the database (700 rows).
- AI model trained: Decision Tree 92.86%, Naive Bayes 99.29%.

How to run the model files (Python, scikit-learn, pandas and oracledb are needed):
python model/generate_dataset.py
python model/train_model.py