import os
import json
from datetime import datetime, timezone
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from pypdf import PdfReader
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

client = genai.Client()
MODEL_ID = "gemini-2.5-flash"

db = None
in_memory_progress = []

if os.path.exists("serviceAccountKey.json"):
    import firebase_admin
    from firebase_admin import credentials, firestore
    cred = credentials.Certificate("serviceAccountKey.json")
    firebase_admin.initialize_app(cred)
    db = firestore.client()
    print("✅ Connected to Firebase Firestore.")
else:
    print("⚠️ Running with in-memory progress storage (add serviceAccountKey.json for Firebase).")

class QuizQuestion(BaseModel):
    question: str = Field(description="The multiple-choice question text")
    options: list[str] = Field(description="Exactly 4 answer choices")
    correct_index: int = Field(description="Zero-based index (0-3) of the correct option")
    explanation: str = Field(description="Clear explanation of why the answer is correct")

class QuizResponse(BaseModel):
    topic: str
    difficulty: str
    questions: list[QuizQuestion]

@app.route("/")
def serve_frontend():
    return send_from_directory(app.static_folder, "index.html")

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "model": MODEL_ID, "firebase": db is not None})

@app.route("/api/chat", methods=["POST"])
def study_chatbot():
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "").strip()
    history = data.get("history", [])

    if not user_message:
        return jsonify({"error": "Message cannot be empty."}), 400

    system_instruction = (
        "You are Learnyzer AI, an encouraging, crystal-clear study tutor. "
        "Explain complex topics step-by-step using bold keywords, bullet points, "
        "and a relatable example or memory trick."
    )

    contents = []
    for turn in history[-8:]:
        role = "user" if turn.get("role") == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=turn.get("text", ""))]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.6,
            ),
        )
        return jsonify({"reply": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/summarize", methods=["POST"])
def summarize_notes():
    extracted_text = ""

    if "file" in request.files:
        uploaded_file = request.files["file"]
        filename = uploaded_file.filename.lower()

        if filename.endswith(".pdf"):
            try:
                reader = PdfReader(uploaded_file)
                extracted_text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
            except Exception as e:
                return jsonify({"error": f"Failed to parse PDF: {str(e)}"}), 400
        elif filename.endswith(".txt"):
            extracted_text = uploaded_file.read().decode("utf-8", errors="ignore").strip()
        else:
            return jsonify({"error": "Only .pdf and .txt files are supported."}), 400

    if not extracted_text:
        if request.is_json:
            extracted_text = (request.get_json(silent=True) or {}).get("text", "").strip()
        else:
            extracted_text = request.form.get("text", "").strip()

    if len(extracted_text) < 30:
        return jsonify({"error": "Please upload a PDF or enter at least 30 characters of notes."}), 400

    trimmed_text = extracted_text[:30000]
    prompt = (
        "Summarize the following study material into clean Markdown revision notes with:\n"
        "1. **Executive Summary** (3-4 sentences)\n"
        "2. **Key Concepts & Definitions** (bullet points)\n"
        "3. **Exam Takeaways & Important Points**\n"
        "4. **Quick Self-Check Question**\n\n"
        f"Study Material:\n{trimmed_text}"
    )

    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.4),
        )
        return jsonify({"summary": response.text, "extracted_text": trimmed_text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/quiz", methods=["POST"])
def generate_quiz():
    data = request.get_json(silent=True) or {}
    topic = data.get("topic", "").strip()
    difficulty = data.get("difficulty", "Medium")
    num_questions = min(max(int(data.get("num_questions", 5)), 1), 15)

    if not topic:
        return jsonify({"error": "Please provide a topic or study notes."}), 400

    prompt = (
        f"Generate a {difficulty}-difficulty multiple-choice quiz with exactly {num_questions} questions "
        f"based on this topic or study content:\n\n{topic[:15000]}"
    )

    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=QuizResponse,
                temperature=0.5,
            ),
        )
        return jsonify(json.loads(response.text))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/progress", methods=["GET", "POST"])
def manage_progress():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        user_id = data.get("user_id", "guest_student")
        score = int(data.get("score", 0))
        total = max(int(data.get("total", 1)), 1)

        record = {
            "user_id": user_id,
            "topic": data.get("topic", "General Study"),
            "difficulty": data.get("difficulty", "Medium"),
            "score": score,
            "total": total,
            "percentage": round((score / total) * 100),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if db:
            db.collection("quiz_progress").add(record)
        else:
            in_memory_progress.append(record)

        return jsonify({"message": "Saved", "record": record}), 201

    user_id = request.args.get("user_id", "guest_student")
    if db:
        docs = db.collection("quiz_progress").where("user_id", "==", user_id).stream()
        records = [doc.to_dict() for doc in docs]
    else:
        records = [r for r in in_memory_progress if r["user_id"] == user_id]

    return jsonify({"user_id": user_id, "attempts": records})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
