
AI Powered Learning assistant using RAG 
=======
# AI-Powered Interactive Learning Assistant

This is a **starter implementation** for the hiring assignment: an interactive learning assistant that generates pre-class/post-class documents, quizzes, and stores progress — implemented as a Streamlit app with modular backend code.

## What is included
- `streamlit_app.py` — Main Streamlit dashboard (UI + flows).
- `backend/llm_client.py` — LLM wrapper (OpenAI / Hugging Face). Mock mode included.
- `backend/rag.py` — Simple RAG functions (Wikipedia fetch + FAISS stub).
- `utils/docgen.py` — Generate DOCX and PDF (using `python-docx` and `fpdf`).
- `utils/quiz.py` — Quiz generation & evaluation helpers (LLM-backed with mock fallback).
- `db.py` — Simple SQLite tracking for topics and quiz attempts.
- `requirements.txt` — Python dependencies.
- `LICENSE` — MIT license.
- `.gitignore` — files to ignore.

## Quick start (local)
1. Create virtualenv:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. (Optional) Provide API keys as environment variables:
- `OPENAI_API_KEY` — for OpenAI calls, or
- `HUGGINGFACE_API_TOKEN` — for Hugging Face inference API.

If **no** API keys are provided the app runs in **mock mode** (UI and flows work; generated content is placeholder deterministic text) — this is useful for offline testing.

3. Run the Streamlit app:
```bash
streamlit run streamlit_app.py
```

Open http://localhost:8501

## Testing & evaluation checklist (map to assignment rubric)
- Pre-class PDF/DOCX: generate for a topic → verify headings, tables, and downloadable files.
- Post-class summary: check "length" selector (short/medium/detailed) and resulting document size.
- Quiz: generate quiz at three difficulty levels; attempt quiz; verify instant scoring and feedback.
- Dashboard: check that attempted topics are saved in `db.sqlite` and progress shows.

## Deployment
Recommended free hosting options (instructions in `deploy_notes.md`):
- Hugging Face Spaces (Streamlit) — easiest for small public demos.
- Streamlit Community Cloud — one-click from GitHub.
- GitHub Pages *only* for static frontends; this project needs a backend, so prefer Spaces/Streamlit Cloud.

## What you must do before submission
- Replace mock LLM code with your API of choice if you want high-quality generation.
- Add your Hugging Face or OpenAI keys in Secrets on deployed platforms.
- Run the endpoint locally, validate files, then push to GitHub and connect to the chosen free host.

---


## Added features
- OpenAI integration in `backend/llm_client.py` (uses `OPENAI_API_KEY` env var). Uses `gpt-4o-mini` and embeddings `text-embedding-3-small` when available.
- FAISS sample store in `backend/faiss_store.py` with `sample_docs/` and a build script `backend/build_faiss_from_sample.py`.
- `git_push.sh` helper and GitHub Actions workflow `/.github/workflows/deploy_hf.yml` for pushing to Hugging Face Spaces.

### How to build FAISS sample index
```bash
cd interactive_learning_assistant
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# install sentence-transformers and faiss-cpu
pip install sentence-transformers faiss-cpu
python backend/build_faiss_from_sample.py
```

### How to run with OpenAI (if you have API key)
```bash
export OPENAI_API_KEY=sk-...
streamlit run streamlit_app.py
```

