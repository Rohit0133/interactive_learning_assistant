# Deployment Notes (Hugging Face Spaces / Streamlit Cloud)

## Hugging Face Spaces (Streamlit)
1. Create a Hugging Face account.
2. Create a new **Space** and choose **Streamlit**.
3. Use the Hugging Face CLI to push this repository to the Space, or upload files via the web UI.
4. Add any required secrets (OPENAI_API_KEY or HUGGINGFACE_API_TOKEN) in the Space settings.
5. If you use large local vector stores, consider rebuilding them on start to avoid large uploads.

Reference: Hugging Face Spaces docs.

## Streamlit Community Cloud
1. Push repo to GitHub.
2. Log into Streamlit Cloud and connect your GitHub repo.
3. Configure secrets in the app settings (OPENAI_API_KEY).
4. Deploy.

Notes:
- Both platforms have free tiers suitable for demos. Use mock mode for testing without keys.
