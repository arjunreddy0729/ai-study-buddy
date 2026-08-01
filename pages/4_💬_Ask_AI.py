"""
💬 Ask AI Tutor — Chat about your study material
"""

import streamlit as st
import sys
sys.path.insert(0, ".")
from utils import get_openai_client, truncate_content, remember_material, current_material_id
import db

st.set_page_config(page_title="Ask AI | AI Study Buddy", page_icon="💬", layout="wide")

st.markdown("# 💬 Ask AI Tutor")
st.markdown("Ask questions about your study material and get clear, detailed explanations.")
st.markdown("---")

# Check for study material
material = st.session_state.get("study_material", "")

if not material:
    st.warning("⚠️ No study material loaded. Go to another page first to upload your notes, or paste content below.")
    material = st.text_area(
        "Or paste study content here:",
        height=200,
        placeholder="Paste your study material to start chatting...",
    )
    if material:
        remember_material(material)
else:
    with st.expander("📖 Loaded Study Material (preview)"):
        st.text(material[:1500] + ("..." if len(material) > 1500 else ""))

if material:
    # Chat history lives in SQLite, keyed to this material
    material_id = current_material_id()
    chat_history = db.get_chat(material_id)

    # Suggested questions
    if not chat_history:
        st.markdown("### 💡 Suggested Questions")
        suggestions = [
            "Explain the main concepts in simple terms",
            "What are the key takeaways from this material?",
            "Give me a real-world analogy for the main topic",
            "What should I focus on for an exam?",
            "Explain this like I'm a beginner",
        ]
        cols = st.columns(3)
        for i, suggestion in enumerate(suggestions[:3]):
            with cols[i]:
                if st.button(f"💬 {suggestion}", key=f"sug_{i}", use_container_width=True):
                    db.add_chat_message(material_id, "user", suggestion)
                    # Generate response
                    client = get_openai_client()
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "system",
                                "content": f"""You are a friendly, expert tutor helping a student understand their study material.
Be clear, use examples and analogies. If asked, break things down step by step.
Use markdown formatting for readability.

STUDY MATERIAL:
{truncate_content(material, 8000)}""",
                            },
                            {"role": "user", "content": suggestion},
                        ],
                        max_tokens=1500,
                        temperature=0.7,
                    )
                    answer = response.choices[0].message.content.strip()
                    db.add_chat_message(material_id, "assistant", answer)
                    st.rerun()

    st.markdown("---")

    # Display chat history
    for msg in chat_history:
        if msg["role"] == "user":
            st.chat_message("user").write(msg["content"])
        else:
            st.chat_message("assistant").write(msg["content"])

    # Chat input
    user_input = st.chat_input("Ask anything about your study material...")

    if user_input:
        db.add_chat_message(material_id, "user", user_input)
        chat_history.append({"role": "user", "content": user_input})
        st.chat_message("user").write(user_input)

        # Build messages for API
        system_msg = {
            "role": "system",
            "content": f"""You are a friendly, expert tutor helping a student understand their study material.
Be clear, use examples and analogies. If asked, break things down step by step.
Use markdown formatting for readability.

STUDY MATERIAL:
{truncate_content(material, 8000)}""",
        }

        # Include last 10 messages for context
        recent_history = chat_history[-10:]
        messages = [system_msg] + recent_history

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                client = get_openai_client()
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    max_tokens=1500,
                    temperature=0.7,
                )
                answer = response.choices[0].message.content.strip()
                st.write(answer)

        db.add_chat_message(material_id, "assistant", answer)

    # Clear chat
    if chat_history:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            db.clear_chat(material_id)
            st.rerun()

else:
    st.info("👆 Paste or upload study material to start chatting with your AI tutor.")
