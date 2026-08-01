"""
🃏 Flashcard Generator — Create active recall flashcards from study material
"""

import streamlit as st
import json
import sys
sys.path.insert(0, ".")
from utils import get_study_material, call_openai_json, truncate_content, current_material_id
import db

st.set_page_config(page_title="Flashcards | AI Study Buddy", page_icon="🃏", layout="wide")

st.markdown("# 🃏 Flashcard Generator")
st.markdown("Generate active recall flashcards from your study material.")
st.markdown("---")

# ─── Custom CSS for flashcards ───
st.markdown("""
<style>
    .flashcard {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 16px;
        padding: 2rem;
        margin: 0.5rem 0;
        min-height: 120px;
        display: flex;
        align-items: center;
        justify-content: center;
        text-align: center;
        font-size: 1.1rem;
        line-height: 1.6;
    }
    .flashcard-q {
        border-left: 4px solid #3b82f6;
        color: #e0e0e0;
    }
    .flashcard-a {
        border-left: 4px solid #22c55e;
        color: #a0a0a0;
        background: rgba(34,197,94,0.03);
    }
    .card-label {
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        margin-bottom: 0.5rem;
    }
    .card-label-q { color: #3b82f6; }
    .card-label-a { color: #22c55e; }
</style>
""", unsafe_allow_html=True)

content = get_study_material()

if content:
    st.markdown("### ⚙️ Flashcard Options")

    col1, col2 = st.columns(2)
    with col1:
        num_cards = st.slider("Number of flashcards", min_value=5, max_value=25, value=10, step=5)
    with col2:
        card_style = st.selectbox(
            "Card Style",
            ["Concept → Definition", "Question → Answer", "Term → Explanation with Example"],
        )

    if st.button("🃏 Generate Flashcards", type="primary", use_container_width=True):
        with st.spinner("Creating flashcards from your material..."):
            system_prompt = f"""You are an expert educator creating flashcards for effective studying.
Generate exactly {num_cards} flashcards from the given material.
Card style: {card_style}

Return a JSON object with this exact structure:
{{"flashcards": [
    {{"front": "question or term", "back": "answer or definition"}},
    ...
]}}

Rules:
- Cover the most important concepts
- Keep fronts concise (1-2 sentences max)
- Keep backs clear and complete but not too long
- Vary difficulty levels
- Return ONLY valid JSON, no other text"""

            user_prompt = f"Create flashcards from this material:\n\n{truncate_content(content)}"

            result = call_openai_json(system_prompt, user_prompt)

            if result and "flashcards" in result:
                material_id = current_material_id()
                deck_id = db.save_deck(material_id, result["flashcards"], card_style)
                st.session_state["deck_id"] = deck_id
                st.session_state["card_index"] = 0
                st.session_state["show_answer"] = False

    # ─── Display Flashcards ───
    # Fall back to the most recent saved deck so a refresh doesn't lose work.
    material_id = current_material_id()
    deck_id = st.session_state.get("deck_id") or db.latest_deck(material_id)

    if deck_id:
        st.session_state["deck_id"] = deck_id
        cards = db.get_cards(deck_id)

    if deck_id and cards:
        st.markdown("---")
        st.markdown(f"### 📚 {len(cards)} Flashcards")

        # Navigation
        if "card_index" not in st.session_state:
            st.session_state["card_index"] = 0
        if "show_answer" not in st.session_state:
            st.session_state["show_answer"] = False

        idx = min(st.session_state["card_index"], len(cards) - 1)
        card = cards[idx]

        # Progress
        st.progress((idx + 1) / len(cards))
        st.markdown(f"**Card {idx + 1} of {len(cards)}**")

        # Show rating badge if this card was already rated
        if card["rating"]:
            rating_emoji = {"hard": "😰 Hard", "medium": "🤔 Medium", "easy": "😎 Easy"}
            due = f" · next review {card['due_date']}" if card["due_date"] else ""
            st.caption(f"Previously rated: {rating_emoji.get(card['rating'], card['rating'])}{due}")

        # Question
        st.markdown(f'<p class="card-label card-label-q">FRONT</p>', unsafe_allow_html=True)
        st.markdown(f'<div class="flashcard flashcard-q">{card["front"]}</div>', unsafe_allow_html=True)

        # Show/hide answer
        if st.button("🔄 Flip Card" if not st.session_state["show_answer"] else "🔄 Hide Answer",
                     use_container_width=True):
            st.session_state["show_answer"] = not st.session_state["show_answer"]
            st.rerun()

        if st.session_state["show_answer"]:
            st.markdown(f'<p class="card-label card-label-a">BACK</p>', unsafe_allow_html=True)
            st.markdown(f'<div class="flashcard flashcard-a">{card["back"]}</div>', unsafe_allow_html=True)

        # Difficulty rating (only shows when answer is visible)
        if st.session_state["show_answer"]:
            st.markdown("**How well did you know this?**")
            diff_col1, diff_col2, diff_col3 = st.columns(3)

            for col, rating, label in [
                (diff_col1, "hard", "😰 Hard"),
                (diff_col2, "medium", "🤔 Medium"),
                (diff_col3, "easy", "😎 Easy"),
            ]:
                with col:
                    if st.button(label, use_container_width=True, key=f"{rating}_{idx}"):
                        db.rate_card(card["id"], rating)
                        if idx < len(cards) - 1:
                            st.session_state["card_index"] = idx + 1
                        st.session_state["show_answer"] = False
                        st.rerun()

        # Navigation buttons
        nav_col1, nav_col2, nav_col3 = st.columns([1, 2, 1])
        with nav_col1:
            if st.button("⬅️ Previous", use_container_width=True, disabled=(idx == 0)):
                st.session_state["card_index"] = max(0, idx - 1)
                st.session_state["show_answer"] = False
                st.rerun()
        with nav_col2:
            if st.button("🔄 Reset Progress", use_container_width=True):
                db.reset_deck_ratings(deck_id)
                st.session_state["card_index"] = 0
                st.session_state["show_answer"] = False
                st.rerun()
        with nav_col3:
            if st.button("➡️ Next", use_container_width=True, disabled=(idx >= len(cards) - 1)):
                st.session_state["card_index"] = min(len(cards) - 1, idx + 1)
                st.session_state["show_answer"] = False
                st.rerun()

        # View all cards
        st.markdown("---")
        with st.expander("📋 View All Flashcards"):
            for i, c in enumerate(cards):
                st.markdown(f"**{i+1}. {c['front']}**")
                st.markdown(f"_{c['back']}_")
                st.markdown("---")

        # Study session summary
        stats = db.deck_stats(deck_id)
        if stats["reviewed"]:
            st.markdown("---")
            st.markdown("### 📊 Study Session Summary")

            rcol1, rcol2, rcol3, rcol4 = st.columns(4)
            with rcol1:
                st.metric("Reviewed", f"{stats['reviewed']}/{stats['total']}")
            with rcol2:
                st.metric("😰 Hard", stats["hard"])
            with rcol3:
                st.metric("🤔 Medium", stats["medium"])
            with rcol4:
                st.metric("😎 Easy", stats["easy"])

            due_today = db.due_cards(deck_id)
            reviewed_and_due = [c for c in due_today if c["rating"]]
            if reviewed_and_due:
                st.warning("🔄 **Due for review today:**")
                for c in reviewed_and_due:
                    st.markdown(f"- **{c['front']}** → _{c['back']}_")

        # Export options
        st.markdown("### 💾 Export Flashcards")
        exp_col1, exp_col2, exp_col3 = st.columns(3)

        # TXT export
        export_text = "\n\n".join([f"Q: {c['front']}\nA: {c['back']}" for c in cards])
        with exp_col1:
            st.download_button(
                "📄 Export as TXT",
                data=export_text,
                file_name="flashcards.txt",
                mime="text/plain",
                use_container_width=True,
            )

        # CSV export (Anki/Quizlet compatible)
        import csv
        import io
        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(["Front", "Back"])
        for c in cards:
            writer.writerow([c["front"], c["back"]])
        csv_data = csv_buffer.getvalue()

        with exp_col2:
            st.download_button(
                "📊 Export as CSV",
                data=csv_data,
                file_name="flashcards.csv",
                mime="text/csv",
                use_container_width=True,
            )

        # JSON export — front/back plus review state, not internal row ids
        json_data = json.dumps(
            {
                "flashcards": [
                    {
                        "front": c["front"],
                        "back": c["back"],
                        "rating": c["rating"],
                        "review_count": c["review_count"],
                        "due_date": c["due_date"],
                    }
                    for c in cards
                ]
            },
            indent=2,
        )
        with exp_col3:
            st.download_button(
                "🔧 Export as JSON",
                data=json_data,
                file_name="flashcards.json",
                mime="application/json",
                use_container_width=True,
            )

        st.caption("💡 CSV format is compatible with Anki and Quizlet for import.")

else:
    st.info("👆 Upload or paste your study material above to get started.")