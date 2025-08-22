import pandas as pd
import joblib
import os
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import MultinomialNB

# Load dataset
df = pd.read_csv("clinical_notes_diagnosis_prediction_modified.csv")

# Extract features and labels
X = df["Clinical Notes"]
y = df["Diagnosis"]

# Convert text to numerical features
vectorizer = TfidfVectorizer(stop_words='english', max_features=5000)
X_tfidf = vectorizer.fit_transform(X)

# Split data
X_train, X_test, y_train, y_test = train_test_split(X_tfidf, y, test_size=0.2, random_state=42)

# Create model directory if not exists
if not os.path.exists("models"):
    os.makedirs("models")

# Train models
models = {
    "random_forest": RandomForestClassifier(),
    "decision_tree": DecisionTreeClassifier(),
    "logistic_regression": LogisticRegression(max_iter=1000),
    "svm": SVC(),
    "knn": KNeighborsClassifier(),
    "naive_bayes": MultinomialNB()
}

# Save models
for name, model in models.items():
    model.fit(X_train, y_train)
    joblib.dump(model, f"models/{name}.pkl")

# Save vectorizer
joblib.dump(vectorizer, "models/vectorizer.pkl")

print("Training complete. Models and vectorizer saved.")
