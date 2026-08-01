"""
❓ Quiz Generator — Auto-generate quiz questions with scoring
"""

import streamlit as st
import json
import sys
sys.path.insert(0, ".")
from utils import get_study_material, call_openai_json, truncate_content, current_material_id
import db

st.set_page_config(page_title="Quiz Me | AI Study Buddy", page_icon="❓", layout="wide")

st.markdown("# ❓ Quiz Me")
st.markdown("Test your understanding with AI-generated questions.")
st.markdown("---")

content = get_study_material()

if content:
    st.markdown("### ⚙️ Quiz Options")

    col1, col2, col3 = st.columns(3)
    with col1:
        num_questions = st.slider("Number of questions", 5, 20, 10, 5)
    with col2:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard", "Mixed"])
    with col3:
        q_type = st.selectbox("Question Type", ["Multiple Choice", "True/False", "Mix of Both"])

    if st.button("❓ Generate Quiz", type="primary", use_container_width=True):
        with st.spinner("Creating your quiz..."):
            system_prompt = f"""You are a professor creating a quiz to test student understanding.
Generate exactly {num_questions} questions at {difficulty} difficulty.
Question type: {q_type}

Return a JSON object with this exact structure:
{{"questions": [
    {{
        "question": "The question text",
        "type": "mcq" or "true_false",
        "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
        "correct_answer": "A",
        "explanation": "Brief explanation of why this is correct"
    }},
    ...
]}}

For true/false questions, options should be ["True", "False"] and correct_answer should be "True" or "False".
For MCQ, correct_answer should be the letter (A, B, C, or D).
Return ONLY valid JSON."""

            user_prompt = f"Create a quiz from this material:\n\n{truncate_content(content)}"

            result = call_openai_json(system_prompt, user_prompt)

            if result and "questions" in result:
                st.session_state["quiz_questions"] = result["questions"]
                st.session_state["quiz_answers"] = {}
                st.session_state["quiz_submitted"] = False
                st.session_state["quiz_score"] = None
                st.session_state["quiz_saved"] = False

    # ─── Display Quiz ───
    if "quiz_questions" in st.session_state:
        questions = st.session_state["quiz_questions"]

        st.markdown("---")
        st.markdown(f"### 📋 Quiz — {len(questions)} Questions")

        if not st.session_state.get("quiz_submitted", False):
            # Show questions
            with st.form("quiz_form"):
                for i, q in enumerate(questions):
                    st.markdown(f"**Q{i+1}. {q['question']}**")

                    if q["type"] == "true_false":
                        answer = st.radio(
                            f"Select answer for Q{i+1}:",
                            q["options"],
                            key=f"q_{i}",
                            label_visibility="collapsed",
                        )
                    else:
                        answer = st.radio(
                            f"Select answer for Q{i+1}:",
                            q["options"],
                            key=f"q_{i}",
                            label_visibility="collapsed",
                        )

                    st.session_state["quiz_answers"][i] = answer
                    st.markdown("---")

                submitted = st.form_submit_button(
                    "✅ Submit Quiz",
                    type="primary",
                    use_container_width=True,
                )

                if submitted:
                    st.session_state["quiz_submitted"] = True
                    st.rerun()

        else:
            # Show results
            correct_count = 0

            for i, q in enumerate(questions):
                user_answer = st.session_state["quiz_answers"].get(i, "")

                # Determine if correct
                is_correct = False
                if q["type"] == "true_false":
                    is_correct = user_answer == q["correct_answer"]
                else:
                    # Check if user selected the option starting with the correct letter
                    is_correct = user_answer.startswith(q["correct_answer"])

                if is_correct:
                    correct_count += 1

                # Display
                icon = "✅" if is_correct else "❌"
                st.markdown(f"**{icon} Q{i+1}. {q['question']}**")

                if is_correct:
                    st.success(f"Your answer: {user_answer} — Correct!")
                else:
                    st.error(f"Your answer: {user_answer}")
                    st.info(f"Correct answer: {q['correct_answer']}")

                with st.expander("💡 Explanation"):
                    st.write(q.get("explanation", "No explanation available."))

                st.markdown("---")

            # Score
            score_pct = round((correct_count / len(questions)) * 100)

            # Record the attempt once, so history survives a refresh
            if not st.session_state.get("quiz_saved"):
                db.save_quiz_attempt(
                    current_material_id(),
                    questions,
                    st.session_state["quiz_answers"],
                    correct_count,
                    len(questions),
                    difficulty,
                )
                st.session_state["quiz_saved"] = True

            st.markdown("### 🏆 Results")
            scol1, scol2, scol3 = st.columns(3)
            with scol1:
                st.metric("Score", f"{correct_count}/{len(questions)}")
            with scol2:
                st.metric("Percentage", f"{score_pct}%")
            with scol3:
                if score_pct >= 80:
                    st.metric("Grade", "🌟 Excellent")
                elif score_pct >= 60:
                    st.metric("Grade", "👍 Good")
                elif score_pct >= 40:
                    st.metric("Grade", "📖 Needs Review")
                else:
                    st.metric("Grade", "🔄 Study More")

            # Retry
            if st.button("🔄 Retake Quiz", use_container_width=True):
                st.session_state["quiz_submitted"] = False
                st.session_state["quiz_answers"] = {}
                st.session_state["quiz_saved"] = False
                st.rerun()

    # ─── Past attempts ───
    history = db.quiz_history(current_material_id())
    if history:
        st.markdown("---")
        st.markdown("### 📈 Your Quiz History")
        for attempt in history:
            pct = round((attempt["score"] / attempt["total"]) * 100) if attempt["total"] else 0
            label = f"{attempt['created_at'][:16].replace('T', ' ')}"
            diff = f" · {attempt['difficulty']}" if attempt["difficulty"] else ""
            st.markdown(f"- **{attempt['score']}/{attempt['total']}** ({pct}%) — {label}{diff}")

else:
    st.info("👆 Upload or paste your study material above to get started.")
