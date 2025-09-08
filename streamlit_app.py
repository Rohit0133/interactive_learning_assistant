import streamlit as st
from backend.llm_client import LLMClient
from backend.rag import SimpleRAG
from utils.docgen import make_docx_bytes, make_pdf_bytes
from utils.quiz import generate_quiz, evaluate_quiz
from db import DB

st.set_page_config(page_title="Interactive Learning Assistant", layout="wide")

st.title("AI-Powered Interactive Learning Assistant")

# Initialize clients
llm = LLMClient()  # auto-detects mock mode if no API key
rag = SimpleRAG()
db = DB("db.sqlite")

with st.sidebar:
    st.header("Session")
    user_name = st.text_input("Your name", value="student")
    st.markdown("---")
    st.header("Topic Input")
    topic = st.text_input("Enter topic (e.g., Arrays)", value="")
    doc_length = st.selectbox("Post-class length", ["Short", "Medium", "Detailed"])
    st.markdown("---")
    st.header("Quiz")
    quiz_difficulty = st.selectbox("Quiz difficulty", ["Easy", "Medium", "Hard"])
    st.markdown("---")
    if st.button("Show attempted topics"):
        attempts = db.get_attempts_for_user(user_name)
        st.write(attempts)

if not topic:
    st.info("Type a topic in the sidebar to get started.")
    st.stop()

st.header(f"📘 Topic: {topic}")

col1, col2 = st.columns(2)

# ------------------ Pre-Class ------------------
with col1:
    st.subheader("Pre-Class Document")
    if st.button("Generate Pre-Class Document"):
        contexts = rag.get_contexts(topic, top_k=2)
        pre_text = llm.generate_preclass(topic, contexts=contexts)

        st.markdown("### 📖 Formatted Preview")
        st.markdown(pre_text, unsafe_allow_html=True)

        st.text_area("Raw Pre-class Content", value=pre_text, height=250)

        docx_bytes = make_docx_bytes(title=f"Preclass - {topic}", body=pre_text)
        pdf_bytes = make_pdf_bytes(title=f"Preclass - {topic}", body=pre_text)
        st.download_button("⬇ Download DOCX", data=docx_bytes, file_name=f"preclass_{topic}.docx")
        st.download_button("⬇ Download PDF", data=pdf_bytes, file_name=f"preclass_{topic}.pdf")

# ------------------ Post-Class ------------------
with col2:
    st.subheader("Post-Class Document")
    if st.button("Generate Post-Class Document"):
        contexts = rag.get_contexts(topic, top_k=3)
        post_text = llm.generate_postclass(topic, length=doc_length, contexts=contexts)

        st.markdown("### 📝 Formatted Preview")
        st.markdown(post_text, unsafe_allow_html=True)

        st.text_area("Raw Post-class Content", value=post_text, height=250)

        docx_bytes = make_docx_bytes(title=f"Postclass - {topic}", body=post_text)
        pdf_bytes = make_pdf_bytes(title=f"Postclass - {topic}", body=post_text)
        st.download_button("⬇ Download DOCX", data=docx_bytes, file_name=f"postclass_{topic}.docx")
        st.download_button("⬇ Download PDF", data=pdf_bytes, file_name=f"postclass_{topic}.pdf")

# ------------------ Quiz ------------------
st.markdown("---")
st.header("🧩 Quiz")
if st.button("Generate Quiz"):
    quiz = generate_quiz(topic, difficulty=quiz_difficulty, llm=llm)
    st.session_state["quiz"] = quiz
    st.session_state["answers"] = {}
    st.write("Quiz generated — answer below and press Submit.")

if "quiz" in st.session_state:
    quiz = st.session_state["quiz"]
    user_answers = {}
    for i, q in enumerate(quiz["questions"], start=1):
        st.write(f"**Q{i}. {q['question']}**")
        if q["type"] == "mcq":
            choice = st.radio(f"Choose answer for Q{i}", q["options"], key=f"q{i}")
            user_answers[i-1] = choice
        else:
            text = st.text_input(f"Answer for Q{i}", key=f"qtext{i}")
            user_answers[i-1] = text
    if st.button("Submit Quiz"):
        score, feedback = evaluate_quiz(quiz, user_answers, llm=llm)
        st.success(f"Score: {score}/{len(quiz['questions'])}")
        for i, f in enumerate(feedback, start=1):
            st.write(f"**Q{i} feedback:** {f}")
        db.add_attempt(user_name, topic, score, len(quiz["questions"]))
        st.write("Attempt saved to local DB.")

# ------------------ Progress ------------------
st.markdown("---")
st.header("📊 Progress & Badges")
stats = db.get_user_stats(user_name)
st.write(stats)
