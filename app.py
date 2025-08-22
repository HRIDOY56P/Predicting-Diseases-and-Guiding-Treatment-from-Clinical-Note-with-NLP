#main file



from flask import Flask, request, jsonify, render_template, redirect, url_for, session, send_file
import joblib
import numpy as np
import os
import fitz  # PyMuPDF
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from questions import questions
import re
from fpdf import FPDF
import io

from flask import Flask
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask import flash

from flask import Flask, request, jsonify, render_template, redirect, url_for, session
import joblib
import numpy as np
import os
import fitz  # PyMuPDF
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from questions import questions
import re

app = Flask(__name__)
bcrypt = Bcrypt(app)
# app.secret_key = 'your_secret_key_here'
app.secret_key = 'arman'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
db = SQLAlchemy(app)
migrate = Migrate(app, db)



# ------------------- Database_Models -------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # 'admin' or 'doctor'


class PatientRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_name = db.Column(db.String(100))
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    clinical_note = db.Column(db.Text)
    disease_prediction = db.Column(db.String(100))
    medicine_group = db.Column(db.String(100))
    medicines = db.Column(db.Text)
    pathology_test = db.Column(db.Text)
    
    
class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    password = db.Column(db.String(200), nullable=False)
    
    
with app.app_context():
    db.create_all()    

# ------------------- doctor login system -------------------
    if not User.query.filter_by(email="doctor@example.com").first():
        hashed_pw = bcrypt.generate_password_hash("doctor_password").decode('utf-8')
        doctor_user = User(email="doctor@example.com", password=hashed_pw, role='doctor')
        db.session.add(doctor_user)
        db.session.commit()
        print("Default doctor user created.")
        
#-------------------------Patient register sytem --------------------        
@app.route("/patient_register", methods=["GET", "POST"])
def patient_register():
    if request.method == "POST":
        name = request.form["name"]
        age = request.form["age"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]

        existing_patient = Patient.query.filter_by(email=email).first()
        if existing_patient:
            flash("Email already registered.", "danger")
            return render_template("patient_register.html")

        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
        new_patient = Patient(name=name, age=age, email=email, phone=phone, password=hashed_pw)
        db.session.add(new_patient)
        db.session.commit()
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("patient_login"))

    return render_template("patient_register.html")
        
#------------------------- Patient login System  ------------------------        
  
@app.route("/patient_login", methods=["GET", "POST"])
def patient_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        patient = Patient.query.filter_by(email=email).first()
        if patient and bcrypt.check_password_hash(patient.password, password):
            session["patient_id"] = patient.id
            session["patient_name"] = patient.name
            flash(f"Welcome {patient.name}!", "success")
            # return redirect(url_for("index_page"))
            return redirect(url_for("note_completion"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("patient_login.html")

#---------------------- Index -------------

@app.route("/index")
def index_page():
    if "patient_id" not in session:
        flash("Please login first.", "danger")
        return redirect(url_for("patient_login"))
    return render_template("index.html", patient_name=session.get("patient_name"))  

# ------------------- Admin Page with Prediction Integration -------------------
@app.route("/admin", methods=["GET", "POST"])
def admin_page():
    analysis_result = None
    completed_text = None
    
    if 'role' not in session or session['role'] != 'admin':
        flash("Please login as admin.", "danger")
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        action = request.form.get("action")

        if action == "analyze":
            clinical_note = request.form["clinical_note"]
            answered, unanswered = [], []

            for q in questions:
                if is_question_answered(q, clinical_note):
                    answered.append(q)
                else:
                    unanswered.append(q)

            completion = round(len(answered) / len(questions) * 100, 2)

            analysis_result = {
                "completion": completion,
                "answered": answered,
                "unanswered": unanswered,
                "original_note": clinical_note
            }

        elif action == "add_missing":
            # Add missing answers to note
            original_note = request.form["original_note"]
            additional_info = ""

            for q in questions:
                answer = request.form.get(q, "")
                if answer:
                    additional_info += f"{q}\nAnswer: {answer}\n\n"

            completed_text = original_note.strip() + "\n\n--- Additional Info Collected ---\n" + additional_info

        elif action == "save":
            # Save final note to DB
            patient = PatientRecord(
                patient_name=request.form["patient_name"],
                age=request.form["age"],
                gender=request.form["gender"],
                clinical_note=request.form["clinical_note"]
            )
            db.session.add(patient)
            db.session.commit()
            return render_template("admin.html", success=True)

    return render_template("admin.html", analysis_result=analysis_result, completed_text=completed_text, success=False)


# ------------------- Doctor Page -------------------
@app.route("/doctor")
def doctor_page():
    if 'role' not in session or session['role'] != 'doctor':
        flash("Please login as doctor.", "danger")
        return redirect(url_for("doctor_login"))

    records = PatientRecord.query.order_by(PatientRecord.id.desc()).all()
    return render_template("doctor.html", records=records)


# ------------------- Edit Patient -------------------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_patient(id):
    record = PatientRecord.query.get_or_404(id)
    if request.method == "POST":
        record.medicine_group = request.form["medicine_group"]
        record.medicines = request.form["medicines"]
        record.pathology_test = request.form["pathology_test"]
        db.session.commit()
        return redirect(url_for("doctor_page"))
    return render_template("edit_patient.html", record=record)

@app.route("/predict_patient/<int:id>", methods=["GET", "POST"])
def predict_patient(id):
    record = PatientRecord.query.get_or_404(id)

    if request.method == "POST":
        # Save updated results
        record.disease_prediction = request.form["disease_prediction"]
        record.medicine_group = request.form["medicine_group"]
        record.medicines = request.form["medicines"]
        record.pathology_test = request.form["pathology_test"]
        db.session.commit()
        return redirect(url_for("doctor_page"))

# Perform prediction using your default model
    model_name = "logistic_regression"
    features = text_vectorizer.transform([record.clinical_note])
    model = models[model_name]
    prediction = model.predict(features)[0]

    disease_info = disease_data.get(prediction, {
        "meaningful_name": "Unknown Disease",
        "description": "No description available.",
        "medicines": [],
        "medicine_group": "",
        "specialists": [],
        "pathology_test": ""
    })

    return render_template(
        "predict_result.html",
        record=record,
        prediction=prediction,
        disease_info=disease_info
    )


# ------------------- Homepage with Buttons -------------------
@app.route("/")
def home():
    return render_template("home.html")

@app.route("/admin_register", methods=["GET", "POST"])
def admin_register():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered.", "danger")
            return render_template("admin_register.html")

        new_user = User(email=email, password=hashed_pw, role='admin')
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful. Please login.", "success")
        return redirect(url_for("admin_login"))

    return render_template("admin_register.html")

@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email, role='admin').first()
        if user and bcrypt.check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['role'] = user.role
            flash("Login successful.", "success")
            return redirect(url_for("admin_page"))
        else:
            flash("Invalid credentials.", "danger")

    return render_template("admin_login.html")

@app.route("/doctor_login", methods=["GET", "POST"])
def doctor_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email, role='doctor').first()
        if user and bcrypt.check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['role'] = user.role
            flash("Doctor login successful.", "success")
            return redirect(url_for("doctor_page"))
        else:
            flash("Invalid credentials.", "danger")

    return render_template("doctor_login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("home"))


# ------------------- Remaining Routes (unchanged) -------------------


# ------------------- Question Matching -------------------
def is_question_answered(question, text):
    keywords = re.findall(r'\w+', question.lower())
    return any(word in text.lower() for word in keywords)

# ------------------- Clinical Note Completion -------------------
@app.route('/note-completion', methods=['GET', 'POST'])
def note_completion():
    if request.method == 'POST':
        input_text = request.form['input_text']
        session['input_text'] = input_text
        answered, unanswered = [], []

        for q in questions:
            if is_question_answered(q, input_text):
                answered.append(q)
            else:
                unanswered.append(q)

        session['answered'] = answered
        session['unanswered'] = unanswered
        session['answers'] = {}
        session['current_index'] = 0

        completion = round(len(answered) / len(questions) * 100, 2)

        return render_template(
            'index.html',
            step="note_analysis",
            completion=completion,
            answered=answered,
            unanswered=unanswered
        )
    return render_template('index.html', step="note_input")

### route index.html

@app.route('/note-ask', methods=['GET', 'POST'])
def note_ask():
    unanswered = session.get('unanswered', [])
    current_index = session.get('current_index', 0)

    if current_index >= len(unanswered):
        return redirect(url_for('note_final'))

    current_question = unanswered[current_index]

    if request.method == 'POST':
        answer = request.form['answer']
        answers = session.get('answers', {})
        answers[current_question] = answer
        session['answers'] = answers
        session['current_index'] = current_index + 1
        return redirect(url_for('note_ask'))

    return render_template('index.html', step="note_ask", question=current_question)

## route index.html

@app.route('/note-final')
def note_final():
    original = session.get('input_text', '')
    answers = session.get('answers', {})

    additional_info = ""
    for question, answer in answers.items():
        additional_info += f"{question}\nAnswer: {answer}\n\n"

    completed_text = original.strip() + "\n\n--- Additional Info Collected ---\n" + additional_info
    session['completed_text'] = completed_text

    return render_template(
        'index.html',
        step="predict_ready",
        completed_text=completed_text
    )






# ------------------- Load Logistic Regression Model -------------------
model = joblib.load("models/logistic_regression.pkl")
text_vectorizer = joblib.load("models/vectorizer.pkl")





# ------------------- Load Disease and Specialist Data -------------------
disease_df = pd.read_csv("Disease_data_info.csv", encoding='latin1')
specialist_df = pd.read_csv("specialist_data.csv")



disease_data = {}
for _, row in disease_df.iterrows():
    disease = row['disease_name']
    disease_data[disease] = {
        "meaningful_name": row['MeaningfullDiseaseName'],
        "description": row['description'],
        "medicines": [med.strip() for med in str(row['medicines']).split(',')],
        "medicine_group": row['medicine group name'],
        "specialists": [spec.strip() for spec in str(row['specialists']).split(',')],
        "pathology_test": row['Pathology test']
    }


# ------------------- PDF Text Extraction -------------------
def extract_text_from_pdf(pdf_file):
    text = ""
    doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
    for page in doc:
        text += page.get_text("text") + "\n"
    return text.strip()

# ------------------- Disease Prediction -------------------
@app.route("/predict", methods=["POST"])
def predict():
    try:
        clinical_note = request.form.get("clinical_note", "")
        uploaded_file = request.files.get("clinical_pdf")

        if uploaded_file and uploaded_file.filename.endswith(".pdf"):
            clinical_note = extract_text_from_pdf(uploaded_file)

        if not clinical_note.strip():
            clinical_note = session.get('completed_text', '')

        if not clinical_note.strip():
            return jsonify({"error": "No input provided. Please enter text or upload a PDF."})

        features = text_vectorizer.transform([clinical_note])
        prediction = model.predict(features)[0]

        disease_info = disease_data.get(prediction, {
            "meaningful_name": "Unknown Disease",
            "description": "No description available.",
            "medicines": [],
            "medicine_group": [],
            "specialists": [],
            "pathology_test": []
        })

        matched_specialists = specialist_df[
            specialist_df['specialist'].isin(disease_info["specialists"])
        ].to_dict(orient='records')

        return render_template(
            "index.html",
            clinical_note=clinical_note,
            prediction=prediction,
            meaningful_name=disease_info.get("meaningful_name", ""),
            description=disease_info.get("description", ""),
            # medicines=disease_info.get("medicines", []),
            # medicine_group=disease_info.get("medicine_group", []),
            specialists=disease_info.get("specialists", []),
            pathology_test=disease_info.get("pathology_test", []),
            matched_specialists=matched_specialists
        )
    except Exception as e:
        return jsonify({"error": str(e)})
# for create another make clinical note purpose--------- 

# ------------------- Question Template PDF Download -------------------
# @app.route('/questionTamplate', methods=['GET', 'POST'])
# def questionTamplate():
#     if request.method == 'POST':
#         answers = [request.form.get(f'answer_{i}') for i in range(len(questions))]
#         note = "\n".join(answers)
#         return render_template('questionTamplate.html', questions=questions, answers=answers, note=note)
#     return render_template('questionTamplate.html', questions=questions)


@app.route('/download', methods=['POST'])
def download():
    answers = request.form.getlist('answers')
    note = "\n".join(answers)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Arial", size=12)
    for line in note.split("\n"):
        pdf.multi_cell(0, 10, line)

    pdf_output = pdf.output(dest='S').encode('latin1')
    pdf_stream = io.BytesIO(pdf_output)

    return send_file(pdf_stream, download_name="clinical_note.pdf", as_attachment=True)



# ---------------------------------------Question Template--------------------------------


import io
from datetime import datetime

# ✅ Define all 55 questions with keys and types
# (Abbreviated here for space, but in your real code, list all full questions/options)
questionsn = [
    {"id": 1, "key": "age", "type": "dropdown"},
    {"id": 2, "key": "gender", "type": "radio"},
    {"id": 3, "key": "symptoms", "type": "multi"},
    {"id": 4, "key": "onset", "type": "dropdown"},
    {"id": 5, "key": "symptom_pattern", "type": "radio"},
    {"id": 6, "key": "triggers", "type": "multi"},
    {"id": 7, "key": "associated_factors", "type": "multi"},
    {"id": 8, "key": "past_conditions", "type": "multi"},
    {"id": 9, "key": "surgery_history", "type": "multi"},
    {"id": 10, "key": "medications", "type": "multi"},
    {"id": 11, "key": "allergies", "type": "multi"},
    {"id": 12, "key": "family_history", "type": "multi"},
    {"id": 13, "key": "smoking", "type": "radio"},
    {"id": 14, "key": "alcohol", "type": "radio"},
    {"id": 15, "key": "drugs", "type": "radio"},
    {"id": 16, "key": "occupation", "type": "dropdown"},
    {"id": 17, "key": "exercise", "type": "radio"},
    {"id": 18, "key": "diet", "type": "dropdown"},
    {"id": 19, "key": "water", "type": "radio"},
    {"id": 20, "key": "sleep", "type": "multi"},
    {"id": 21, "key": "fever_fatigue_weightloss", "type": "multi"},
    {"id": 22, "key": "gi_issues", "type": "multi"},
    {"id": 23, "key": "cardiac_respiratory", "type": "multi"},
    {"id": 24, "key": "urinary_bowel", "type": "multi"},
    {"id": 25, "key": "vitals_recent", "type": "dropdown"},
    {"id": 26, "key": "visible_signs", "type": "multi"},
    {"id": 27, "key": "mental_health_recent", "type": "radio"},
    {"id": 28, "key": "mood_energy_behavior", "type": "multi"},
    {"id": 29, "key": "concentration_sleep", "type": "multi"},
    {"id": 30, "key": "self_harm_thoughts", "type": "radio"},
    {"id": 31, "key": "last_menstrual", "type": "dropdown"},
    {"id": 32, "key": "menstrual_regular", "type": "radio"},
    {"id": 33, "key": "pregnancy", "type": "radio"},
    {"id": 34, "key": "contraception", "type": "multi"},
    {"id": 35, "key": "gynecological_issues", "type": "multi"},
    {"id": 36, "key": "birth_term", "type": "radio"},
    {"id": 37, "key": "child_vaccination", "type": "radio"},
    {"id": 38, "key": "child_development", "type": "radio"},
    {"id": 39, "key": "child_behavior", "type": "multi"},
    {"id": 40, "key": "food_allergies", "type": "multi"},
    {"id": 41, "key": "severe_allergy_reaction", "type": "radio"},
    {"id": 42, "key": "immune_autoimmune", "type": "multi"},
    {"id": 43, "key": "joint_pain", "type": "radio"},
    {"id": 44, "key": "back_neck_pain", "type": "multi"},
    {"id": 45, "key": "trauma_injury", "type": "radio"},
    {"id": 46, "key": "vision_hearing", "type": "multi"},
    {"id": 47, "key": "numbness_weakness", "type": "multi"},
    {"id": 48, "key": "seizures_fainting", "type": "multi"},
    {"id": 49, "key": "recent_travel", "type": "radio"},
    {"id": 50, "key": "contact_with_sick", "type": "multi"},
    {"id": 51, "key": "hazard_exposure", "type": "radio"},
    {"id": 52, "key": "recent_tests", "type": "multi"},
    {"id": 53, "key": "recent_hospitalization", "type": "radio"},
    {"id": 54, "key": "main_concern", "type": "dropdown"},
    {"id": 55, "key": "other_doctors", "type": "multi"},
]

def generate_medical_note(answers):
    today = datetime.now().strftime("%B %d, %Y")
    note = ""

    # Patient demographics
    age = answers.get("age", "")
    gender = answers.get("gender", "")
    note += f"The patient is a {age.lower()} {gender.lower()} "

    # Past history
    past_conditions = ", ".join(answers.get("past_conditions", []))
    if past_conditions and past_conditions.lower() != "none":
        note += f"with a history of {past_conditions}. "
    else:
        note += "with no significant past medical history. "

    # Presenting symptoms
    symptoms = ", ".join(answers.get("symptoms", []))
    onset = answers.get("onset", "")
    if symptoms:
        note += f"The patient presented on {today} with {symptoms.lower()} starting {onset.lower()}. "

    # Allergies
    allergies = ", ".join(answers.get("allergies", []))
    if allergies and allergies.lower() != "no":
        note += f"Allergic to {allergies.lower()}. "
    else:
        note += "No known drug allergies. "

    # Social history
    smoking = answers.get("smoking", "")
    alcohol = answers.get("alcohol", "")
    drugs = answers.get("drugs", "")
    if smoking or alcohol or drugs:
        note += f"Social history reveals smoking status: {smoking.lower()}, alcohol use: {alcohol.lower()}, recreational drug use: {drugs.lower()}. "

    # Family history
    family_history = ", ".join(answers.get("family_history", []))
    if family_history and family_history.lower() != "no":
        note += f"Family history significant for {family_history.lower()}. "

    # Associated symptoms
    gi_issues = ", ".join(answers.get("gi_issues", []))
    if gi_issues and gi_issues.lower() != "none":
        note += f"Gastrointestinal symptoms include {gi_issues.lower()}. "

    cardiac_respiratory = ", ".join(answers.get("cardiac_respiratory", []))
    if cardiac_respiratory and cardiac_respiratory.lower() != "none":
        note += f"Cardiac/respiratory symptoms include {cardiac_respiratory.lower()}. "

    urinary_bowel = ", ".join(answers.get("urinary_bowel", []))
    if urinary_bowel and urinary_bowel.lower() != "none":
        note += f"Genitourinary symptoms include {urinary_bowel.lower()}. "

    # Examination/Vitals
    vitals = answers.get("vitals_recent", "")
    if vitals and vitals.lower() != "no":
        note += f"Recent vitals were reported as {vitals.lower()}. "

    # Mental health
    mental_health = answers.get("mental_health_recent", "")
    if mental_health and mental_health.lower() != "no":
        note += f"Psychological symptoms reported: {mental_health.lower()}. "

    # Main concern
    main_concern = answers.get("main_concern", "")
    if main_concern:
        note += f"The main concern for this visit is {main_concern.lower()}. "

    note += "Further evaluation and investigations will guide the final diagnosis and management plan."

    return note

@app.route("/create_note", methods=["GET", "POST"])
def create_note():
    if request.method == "POST":
        answers = {}
        for q in questionsn:
            if q["type"] == "multi":
                ans = request.form.getlist(f"q{q['id']}")
            else:
                ans = request.form.get(f"q{q['id']}")
            if ans:
                answers[q["key"]] = ans

        note = generate_medical_note(answers)

        if "download" in request.form:
            buffer = io.BytesIO()
            buffer.write(note.encode())
            buffer.seek(0)
            return send_file(buffer, as_attachment=True, download_name="medical_note.txt", mimetype="text/plain")

        return render_template("medical_note.html", note=note)

    return render_template("create_note.html", questionsn=questionsn)




# ------------------- Chatbot -------------------
df = pd.read_csv('medquad.csv')[['question', 'answer']].dropna()
chat_vectorizer = TfidfVectorizer()
tfidf_matrix = chat_vectorizer.fit_transform(df['question'])

def get_best_answer(user_question):
    user_vec = chat_vectorizer.transform([user_question])
    similarity = cosine_similarity(user_vec, tfidf_matrix)
    score = similarity.max()
    if score < 0.3:
        return "Sorry, I can only answer health-related questions."
    best_idx = similarity.argmax()
    return df.iloc[best_idx]['answer']

@app.route('/chat', methods=['POST'])
def chat():
    user_input = request.json.get('message', '')
    response = get_best_answer(user_input)
    return jsonify({'response': response})








# ------------------- Standard Pages -------------------
#@app.route('/')
#def home():
    #return redirect(url_for('note_completion'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/features')
def features():
    return render_template('features.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

# ------------------- Run -------------------
if __name__ == "__main__":
    app.run(debug=True)
