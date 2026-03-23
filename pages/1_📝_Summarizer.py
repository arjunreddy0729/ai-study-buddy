"""
📝 Smart Summarizer — Condense study material into key concepts
"""

import streamlit as st
import sys
sys.path.insert(0, ".")
from utils import get_study_material, call_openai, truncate_content

st.set_page_config(page_title="Summarizer | AI Study Buddy", page_icon="📝", layout="wide")

st.markdown("# 📝 Smart Summarizer")
st.markdown("Upload your notes and get AI-powered summaries at your preferred detail level.")
st.markdown("---")

# Input
content = get_study_material()

if content:
    st.markdown("### ⚙️ Summary Options")

    col1, col2 = st.columns(2)
    with col1:
        detail_level = st.select_slider(
            "Detail Level",
            options=["Brief (TL;DR)", "Standard", "Detailed", "Comprehensive"],
            value="Standard",
        )
    with col2:
        focus = st.selectbox(
            "Focus Area",
            ["General Overview", "Key Concepts & Definitions", "Formulas & Equations", "Examples & Applications", "Timeline & Events"],
        )

    include_bullets = st.checkbox("Include bullet-point key takeaways", value=True)

    if st.button("📝 Generate Summary", type="primary", use_container_width=True):
        with st.spinner("Analyzing and summarizing your material..."):
            system_prompt = """You are an expert academic tutor and summarizer. 
Your job is to create clear, accurate, well-organized summaries of study material.
Always preserve important terminology, definitions, and key relationships.
Use markdown formatting for readability."""

            user_prompt = f"""Summarize the following study material.

Detail level: {detail_level}
Focus area: {focus}
{"Include a bullet-point list of 5-10 key takeaways at the end." if include_bullets else ""}

STUDY MATERIAL:
{truncate_content(content)}"""

            result = call_openai(system_prompt, user_prompt, temperature=0.5)

            if result:
                st.markdown("---")
                st.markdown("### 📋 Summary")
                st.markdown(result)

                # Word count comparison
                original_words = len(content.split())
                summary_words = len(result.split())
                reduction = round((1 - summary_words / original_words) * 100) if original_words > 0 else 0

                st.markdown("---")
                mcol1, mcol2, mcol3 = st.columns(3)
                with mcol1:
                    st.metric("Original", f"{original_words} words")
                with mcol2:
                    st.metric("Summary", f"{summary_words} words")
                with mcol3:
                    st.metric("Reduction", f"{reduction}%")

                # Copy button
                st.download_button(
                    "💾 Download Summary",
                    data=result,
                    file_name="summary.md",
                    mime="text/markdown",
                )
else:
    st.info("👆 Upload or paste your study material above to get started.")
