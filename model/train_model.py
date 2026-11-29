import os
import joblib
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import BernoulliNB
from sklearn.metrics import accuracy_score

folder = os.path.dirname(os.path.abspath(__file__))
data = pd.read_csv(os.path.join(folder, "dataset.csv"))

X = data.drop(columns=["disease"])
y = data["disease"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

tree = DecisionTreeClassifier(random_state=42)
tree.fit(X_train, y_train)
tree_accuracy = accuracy_score(y_test, tree.predict(X_test))

bayes = BernoulliNB()
bayes.fit(X_train, y_train)
bayes_accuracy = accuracy_score(y_test, bayes.predict(X_test))

print("Decision Tree accuracy:", round(tree_accuracy * 100, 2), "%")
print("Naive Bayes accuracy:", round(bayes_accuracy * 100, 2), "%")

joblib.dump(bayes, os.path.join(folder, "disease_model.pkl"))
joblib.dump(list(X.columns), os.path.join(folder, "symptom_columns.pkl"))

sample = pd.DataFrame([{c: 0 for c in X.columns}])
sample.loc[0, ["Fever", "Cough", "Body Pain"]] = 1
probabilities = bayes.predict_proba(sample)[0]
best = probabilities.argmax()
print("Test prediction:", bayes.classes_[best], round(probabilities[best] * 100, 2), "%")