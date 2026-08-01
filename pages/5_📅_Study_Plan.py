"""
📅 Study Plan Generator — AI-powered study schedule with spaced repetition
"""

import streamlit as st
from datetime import datetime, timedelta
import json
import sys
sys.path.insert(0, ".")
from utils import get_study_material, call_openai, call_openai_json, truncate_content, current_material_id
import db

st.set_page_config(page_title="Study Plan | AI Study Buddy", page_icon="📅", layout="wide")

st.markdown("# 📅 Study Plan Generator")
st.markdown("Get a personalized, day-by-day study schedule with spaced repetition built in.")
st.markdown("---")

content = get_study_material()

if content:
    st.markdown("### ⚙️ Plan Settings")

    col1, col2 = st.columns(2)
    with col1:
        exam_date = st.date_input(
            "📆 Exam / Deadline Date",
            value=datetime.now().date() + timedelta(days=7),
            min_value=datetime.now().date() + timedelta(days=1),
        )
    with col2:
        hours_per_day = st.slider("⏰ Hours available per day", 1, 8, 3)

    col3, col4 = st.columns(2)
    with col3:
        study_style = st.selectbox(
            "📖 Study Style",
            ["Balanced (mix of all techniques)", "Active Recall Heavy (flashcards + quizzes)",
             "Deep Understanding (summaries + explanations)", "Cramming (key points only)"],
        )
    with col4:
        difficulty_level = st.selectbox(
            "📊 How comfortable are you with this material?",
            ["Beginner — seeing it for the first time", "Intermediate — need to review and practice",
             "Advanced — just need a refresher"],
        )

    if st.button("📅 Generate Study Plan", type="primary", use_container_width=True):
        days_until_exam = (exam_date - datetime.now().date()).days

        with st.spinner(f"Creating your {days_until_exam}-day study plan..."):
            system_prompt = """You are an expert study coach who creates personalized study plans
based on spaced repetition and active recall research.

Create a detailed day-by-day study plan. Return a JSON object with this structure:
{
    "overview": "Brief overview of the study strategy",
    "topics": ["Topic 1", "Topic 2", "Topic 3"],
    "days": [
        {
            "day": 1,
            "date": "Day 1",
            "focus": "Main focus for this day",
            "tasks": [
                {"time": "30 min", "activity": "Read and summarize Chapter 1", "type": "reading"},
                {"time": "20 min", "activity": "Create flashcards for key terms", "type": "active_recall"},
                {"time": "10 min", "activity": "Quick self-quiz on concepts", "type": "testing"}
            ],
            "tip": "A helpful study tip for this day"
        }
    ],
    "final_tips": ["Tip 1", "Tip 2", "Tip 3"]
}

Activity types: reading, active_recall, testing, review, break
Include spaced repetition — review previous topics on later days.
Return ONLY valid JSON."""

            user_prompt = f"""Create a study plan with these parameters:
- Days until exam: {days_until_exam}
- Hours per day: {hours_per_day}
- Study style: {study_style}
- Comfort level: {difficulty_level}

Study material to cover:
{truncate_content(content, 6000)}"""

            result = call_openai_json(system_prompt, user_prompt)

            if result:
                db.save_plan(current_material_id(), result, exam_date.isoformat())

    # ─── Display Study Plan ───
    plan = db.latest_plan(current_material_id())

    if plan:
        st.markdown("---")
        st.markdown("### 📋 Your Personalized Study Plan")

        # Overview
        if "overview" in plan:
            st.info(f"📌 **Strategy:** {plan['overview']}")

        # Topics extracted
        topics = plan.get("topics") or []
        if topics:
            st.markdown("**Key Topics Identified:**")
            topic_cols = st.columns(min(len(topics), 4))
            for i, topic in enumerate(topics[:4]):
                with topic_cols[i]:
                    st.markdown(f"🔹 {topic}")

        st.markdown("---")

        # Day-by-day schedule
        days = plan.get("days") or []
        if days:
            for i, day_data in enumerate(days):
                day_num = day_data.get("day", i + 1)
                focus = day_data.get("focus", "Study session")
                tasks = day_data.get("tasks", [])
                tip = day_data.get("tip", "")

                with st.expander(f"📅 Day {day_num} — {focus}", expanded=(i < 2)):
                    # Tasks
                    for task in tasks:
                        time_str = task.get("time", "")
                        activity = task.get("activity", "")
                        task_type = task.get("type", "reading")

                        # Emoji based on type
                        type_emoji = {
                            "reading": "📖",
                            "active_recall": "🃏",
                            "testing": "❓",
                            "review": "🔄",
                            "break": "☕",
                        }.get(task_type, "📌")

                        st.markdown(f"{type_emoji} **[{time_str}]** {activity}")

                    if tip:
                        st.caption(f"💡 Tip: {tip}")

        # Final tips
        if "final_tips" in plan:
            st.markdown("---")
            st.markdown("### 💡 Final Tips")
            for tip in plan["final_tips"]:
                st.markdown(f"✅ {tip}")

        # Export plan
        plan_text = f"Study Plan\n{'='*50}\n\n"
        if "overview" in plan:
            plan_text += f"Strategy: {plan['overview']}\n\n"
        for i, day_data in enumerate(days):
            plan_text += f"\nDay {day_data.get('day', i + 1)}: {day_data.get('focus', '')}\n"
            plan_text += "-" * 30 + "\n"
            for task in day_data.get("tasks", []):
                plan_text += f"  [{task.get('time', '')}] {task.get('activity', '')}\n"
            if day_data.get("tip"):
                plan_text += f"  Tip: {day_data['tip']}\n"

        st.download_button(
            "💾 Download Study Plan",
            data=plan_text,
            file_name="study_plan.txt",
            mime="text/plain",
            use_container_width=True,
        )

else:
    st.info("👆 Upload or paste your study material above to get started.")