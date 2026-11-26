# Learnyzer - The Ultimate AI Study Hub

An AI-powered web platform designed to help students study smarter, understand difficult topics, summarize PDFs, generate practice quizzes, and track learning progress using Google Gemini.

## Features
- **AI Study Chatbot**: Step-by-step doubt solver with Markdown support.
- **PDF & Notes Summarizer**: Upload study notes or `.pdf` files to generate structured revision summaries.
- **AI Quiz Generator**: Build customized multiple-choice questions with instant scoring.
- **Progress Dashboard**: Monitor scores and track your study trajectory.

## Tech Stack
- **AI**: Google Gemini (`gemini-2.5-flash`) via official `google-genai` SDK
- **Backend**: Python / Flask
- **Database / Auth**: Firebase Firestore (optional, falls back to in-memory store)
- **Frontend**: HTML5, CSS3, JavaScript, Tailwind CSS

## Quick Start
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Create a `.env` file and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   ```
3. Run the application:
   ```bash
   python app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.
