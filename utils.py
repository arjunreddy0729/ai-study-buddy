"""
Shared utilities for AI Study Buddy
- PDF text extraction
- Text chunking for large documents
- OpenAI API wrapper
"""

import streamlit as st
from openai import OpenAI
import json
import re


def get_openai_client():
    """Get OpenAI client from session state."""
    api_key = st.session_state.get("openai_api_key") or st.secrets.get("openai", {}).get("api_key")
    if not api_key:
        st.error("⚠️ Please enter your OpenAI API key on the Home page sidebar.")
        st.stop()
    return OpenAI(api_key=api_key)


def extract_text_from_pdf(uploaded_file) -> str:
    """Extract text from an uploaded PDF file."""
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(uploaded_file)
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n\n".join(text_parts)
    except Exception as e:
        st.error(f"Error reading PDF: {e}")
        return ""


def get_study_material() -> str:
    """Unified input: upload PDF, TXT, or paste text. Returns the content string."""
    st.markdown("### 📄 Input Your Study Material")

    input_method = st.radio(
        "Choose input method:",
        ["📋 Paste Text", "📎 Upload PDF", "📎 Upload TXT"],
        horizontal=True,
    )

    content = ""

    if input_method == "📋 Paste Text":
        content = st.text_area(
            "Paste your notes or lecture content here:",
            height=250,
            placeholder="Paste your lecture notes, textbook content, or any study material here...",
        )

    elif input_method == "📎 Upload PDF":
        uploaded = st.file_uploader("Upload a PDF file", type=["pdf"])
        if uploaded:
            with st.spinner("Extracting text from PDF..."):
                content = extract_text_from_pdf(uploaded)
            if content:
                with st.expander("📖 Extracted Text Preview"):
                    st.text(content[:2000] + ("..." if len(content) > 2000 else ""))

    elif input_method == "📎 Upload TXT":
        uploaded = st.file_uploader("Upload a text file", type=["txt"])
        if uploaded:
            content = uploaded.read().decode("utf-8")
            with st.expander("📖 Extracted Text Preview"):
                st.text(content[:2000] + ("..." if len(content) > 2000 else ""))

    # Store in session state for cross-page access
    if content:
        st.session_state["study_material"] = content

    return content


def call_openai(system_prompt: str, user_prompt: str, temperature: float = 0.7) -> str:
    """Make an OpenAI API call with error handling."""
    client = get_openai_client()

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=2000,
            temperature=temperature,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"OpenAI API error: {e}")
        return ""


def call_openai_json(system_prompt: str, user_prompt: str) -> dict | list | None:
    """Make an OpenAI call expecting JSON output."""
    client = get_openai_client()

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=3000,
            temperature=0.7,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content.strip()
        return json.loads(raw)
    except json.JSONDecodeError:
        # Try to extract JSON from markdown fences
        match = re.search(r"```json\s*(.*?)\s*```", raw, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        st.error("Failed to parse AI response as JSON.")
        return None
    except Exception as e:
        st.error(f"OpenAI API error: {e}")
        return None


def truncate_content(content: str, max_chars: int = 12000) -> str:
    """Truncate content to fit within token limits."""
    if len(content) > max_chars:
        return content[:max_chars] + "\n\n[Content truncated for processing...]"
    return content
