# 📚 AI Study Buddy — Intelligent Study Assistant

An AI-powered study tool that transforms lecture notes and PDFs into summaries, flashcards, quizzes, and interactive Q&A — helping students study smarter with active recall and AI-generated explanations.

![Python](https://img.shields.io/badge/Python-3.8+-blue?style=flat-square&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.30+-red?style=flat-square&logo=streamlit)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-green?style=flat-square&logo=openai)

## Problem Statement

Students spend hours re-reading notes — one of the least effective study methods. Research shows **active recall** (flashcards, self-testing) and **elaborative interrogation** (asking "why" and "how") are far more effective. This app automates these techniques using AI.

## Features

| Feature | Description |
|---------|------------|
| 📝 **Smart Summarizer** | Condense notes with adjustable detail levels and focus areas |
| 🃏 **Flashcard Generator** | Auto-create Q&A flashcards with flip-card UI and shuffle |
| ❓ **Quiz Generator** | MCQ & True/False with difficulty control, auto-scoring, and explanations |
| 💬 **AI Tutor Chat** | Ask follow-up questions, get analogies, and have concepts explained |

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Streamlit (multi-page app) |
| AI Model | OpenAI GPT-4o-mini |
| PDF Processing | PyPDF2 |
| Language | Python 3.8+ |

## Architecture

```
User Input (PDF / TXT / Paste)
         ↓
   Text Extraction (PyPDF2)
         ↓
   Content Preprocessing (chunking, truncation)
         ↓
   ┌─────────────┬──────────────┬──────────────┬───────────────┐
   │  Summarizer  │  Flashcards  │  Quiz Gen    │  AI Chat      │
   │  (prose)     │  (JSON→cards)│  (JSON→form) │  (multi-turn) │
   └─────────────┴──────────────┴──────────────┴───────────────┘
         ↓                ↓              ↓               ↓
   Markdown output   Flip-card UI   Scored quiz    Chat interface
```

## Setup

### 1. Get API Key

- **OpenAI API Key** — Sign up at [platform.openai.com](https://platform.openai.com)

### 2. Clone & Install

```bash
git clone https://github.com/arjunreddy0729/ai-study-buddy.git
cd ai-study-buddy
pip install -r requirements.txt
```

### 3. Run

```bash
streamlit run Home.py
```

The app opens at `http://localhost:8501`. Enter your OpenAI API key in the sidebar.

## Project Structure

```
ai-study-buddy/
├── Home.py                    # Landing page with feature overview
├── utils.py                   # Shared utilities (PDF extraction, OpenAI calls)
├── pages/
│   ├── 1_📝_Summarizer.py    # Smart summary generation
│   ├── 2_🃏_Flashcards.py    # Flashcard generator with flip UI
│   ├── 3_❓_Quiz_Me.py       # Quiz generator with auto-scoring
│   └── 4_💬_Ask_AI.py        # Interactive AI tutor chat
├── requirements.txt
├── .gitignore
└── README.md
```

## Usage Examples

1. **Before an exam** — Upload lecture slides PDF → generate quiz → test yourself
2. **While reading** — Paste textbook section → create flashcards → use spaced repetition
3. **Confused about a concept** — Upload notes → ask AI tutor to explain with analogies
4. **Quick review** — Upload notes → get a brief summary of key points

## Author

**Kadari Arjun Reddy** — [GitHub](https://github.com/arjunreddy0729) · [LinkedIn](https://linkedin.com/in/arjun-reddy-95ba4934a) · [Portfolio](https://portfolio-five-mu-uqg1xqnq7l.vercel.app/)
