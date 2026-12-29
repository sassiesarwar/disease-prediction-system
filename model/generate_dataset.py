import os
import random
import oracledb
import pandas as pd

random.seed(42)

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "website", ".env"))
connection = oracledb.connect(
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    dsn=os.getenv("DB_DSN"),
)
cursor = connection.cursor()

cursor.execute("SELECT symptom_name FROM symptoms ORDER BY symptom_name")
all_symptoms = [row[0] for row in cursor.fetchall()]

cursor.execute("""
    SELECT d.disease_name, s.symptom_name
    FROM disease_symptoms ds
    JOIN diseases d ON d.disease_id = ds.disease_id
    JOIN symptoms s ON s.symptom_id = ds.symptom_id
""")

disease_symptoms = {}
for disease, symptom in cursor.fetchall():
    disease_symptoms.setdefault(disease, []).append(symptom)

cursor.close()
connection.close()

rows = []
for disease, symptom_list in disease_symptoms.items():
    for _ in range(100):
        count = random.randint(max(1, len(symptom_list) - 2), len(symptom_list))
        chosen = random.sample(symptom_list, count)
        if random.random() < 0.3:
            extra = random.choice([s for s in all_symptoms if s not in symptom_list])
            chosen.append(extra)
        row = {s: (1 if s in chosen else 0) for s in all_symptoms}
        row["disease"] = disease
        rows.append(row)

data = pd.DataFrame(rows)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dataset.csv")
data.to_csv(path, index=False)

print(data.shape)
print(data["disease"].value_counts())