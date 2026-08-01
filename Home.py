"""
AI Study Buddy — Your Intelligent Study Assistant
Built by Kadari Arjun Reddy

Real-world problem: Students spend hours re-reading notes inefficiently.
This app uses AI to transform any lecture material into:
  - Concise summaries
  - Flashcards for active recall
  - Quiz questions for self-testing
  - Interactive Q&A for concept clarification

Tech: OpenAI GPT-4o-mini, Streamlit, PyPDF2, Python
"""

import streamlit as st

st.set_page_config(
    page_title="AI Study Buddy",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');

    .stApp { font-family: 'DM Sans', sans-serif; }

    .hero-container {
        text-align: center;
        padding: 3rem 1rem 2rem;
    }
    .hero-container h1 {
        font-size: 3rem;
        font-weight: 800;
        margin-bottom: 0.5rem;
    }
    .hero-container .gradient-text {
        background: linear-gradient(135deg, #3b82f6, #8b5cf6, #ec4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .hero-container p {
        color: #888;
        font-size: 1.15rem;
        max-width: 600px;
        margin: 0 auto;
    }

    .feature-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px;
        padding: 2rem;
        text-align: center;
        transition: all 0.3s ease;
        height: 100%;
    }
    .feature-card:hover {
        border-color: rgba(139,92,246,0.3);
        background: rgba(139,92,246,0.05);
        transform: translateY(-2px);
    }
    .feature-icon { font-size: 2.5rem; margin-bottom: 1rem; }
    .feature-title { font-size: 1.2rem; font-weight: 700; color: #f5f5f5; margin-bottom: 0.5rem; }
    .feature-desc { color: #888; font-size: 0.9rem; line-height: 1.6; }

    .step-number {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 32px;
        height: 32px;
        border-radius: 50%;
        background: linear-gradient(135deg, #3b82f6, #8b5cf6);
        color: white;
        font-weight: 700;
        font-size: 0.9rem;
        margin-right: 0.75rem;
    }
</style>
""", unsafe_allow_html=True)

# ─── Sidebar ───
with st.sidebar:
    st.header("🔑 Configuration")
    st.markdown("---")

    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        placeholder="sk-...",
        help="Get your key at platform.openai.com",
    )

    if api_key:
        st.session_state["openai_api_key"] = api_key
        st.success("✅ API Key saved")
    elif "openai_api_key" not in st.session_state:
        st.warning("Enter your OpenAI API key to get started")

    st.markdown("---")
    st.markdown("### 📖 Pages")
    st.markdown("""
    - **Home** — Overview
    - **📝 Summarizer** — Upload notes → get summaries
    - **🃏 Flashcards** — Generate active recall cards
    - **❓ Quiz Me** — Auto-generate quiz questions
    - **💬 Ask AI** — Chat about your study material
    - **📅 Study Plan** — Build a day-by-day schedule
    """)

    st.markdown("---")
    st.markdown(
        "<p style='color:#666; font-size:0.8rem; text-align:center;'>"
        "Built by Kadari Arjun Reddy<br/>"
        "OpenAI GPT + Streamlit + Python"
        "</p>",
        unsafe_allow_html=True,
    )

# ─── Hero Section ───
st.markdown("""
<div class="hero-container">
    <h1>📚 AI <span class="gradient-text">Study Buddy</span></h1>
    <p>Upload your lecture notes, PDFs, or paste text — and let AI transform them into summaries, flashcards, quizzes, and interactive explanations.</p>
</div>
""", unsafe_allow_html=True)

st.markdown("<br/>", unsafe_allow_html=True)

# ─── Feature Cards ───
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    <div class="feature-card">
        <div class="feature-icon">📝</div>
        <div class="feature-title">Smart Summaries</div>
        <div class="feature-desc">Condense 50-page notes into key concepts with adjustable detail levels</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-card">
        <div class="feature-icon">🃏</div>
        <div class="feature-title">Flashcard Generator</div>
        <div class="feature-desc">Auto-create Q&A flashcards for spaced repetition and active recall</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="feature-card">
        <div class="feature-icon">❓</div>
        <div class="feature-title">Quiz Generator</div>
        <div class="feature-desc">Multiple choice & short answer questions with difficulty control</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown("""
    <div class="feature-card">
        <div class="feature-icon">💬</div>
        <div class="feature-title">Ask AI Tutor</div>
        <div class="feature-desc">Chat with AI about your material — get explanations, examples, and analogies</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br/><br/>", unsafe_allow_html=True)

# ─── How It Works ───
st.markdown("### How It Works")
st.markdown("")

steps = [
    ("1", "Upload Material", "Upload a PDF, paste lecture notes, or type any study content"),
    ("2", "Choose Your Tool", "Pick from Summarizer, Flashcards, Quiz, or AI Chat"),
    ("3", "AI Processes", "GPT-4o-mini analyzes your content and generates study materials"),
    ("4", "Study Smarter", "Review summaries, flip flashcards, take quizzes, or ask follow-ups"),
]

for num, title, desc in steps:
    st.markdown(
        f'<p><span class="step-number">{num}</span>'
        f'<strong>{title}</strong> — {desc}</p>',
        unsafe_allow_html=True,
    )

st.markdown("<br/>", unsafe_allow_html=True)

# ─── Quick Start ───
st.info("👈 **Get started:** Enter your OpenAI API key in the sidebar, then navigate to any tool page using the sidebar menu.")

# ─── Stats ───
st.markdown("---")
scol1, scol2, scol3 = st.columns(3)
with scol1:
    st.metric("Supported Formats", "PDF, TXT, Paste")
with scol2:
    st.metric("AI Model", "GPT-4o-mini")
with scol3:
    st.metric("Tools", "5 Study Modes")
