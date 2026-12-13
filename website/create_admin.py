import os

import oracledb
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

username = input("Admin username: ").strip()
password = input("Admin password: ")

connection = oracledb.connect(
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    dsn=os.getenv("DB_DSN"),
)
cursor = connection.cursor()
try:
    cursor.execute(
        "INSERT INTO admins (username, password_hash) VALUES (:1, :2)",
        [username, generate_password_hash(password)],
    )
    connection.commit()
    print("Admin created successfully")
except oracledb.IntegrityError:
    print("This username already exists")
cursor.close()
connection.close()