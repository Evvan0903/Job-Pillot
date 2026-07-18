# JobPilot Public Deployment Guide

The rubric requires the application to be deployed and accessible through a public URL at grading time. The recommended deployment path is Streamlit Community Cloud because this project is already a Streamlit app and includes a lightweight `requirements.txt`.

## Recommended: Streamlit Community Cloud

1. Create a GitHub repository for this project.
2. Upload the contents of the `submission/` folder to the root of that GitHub repository.
3. Go to Streamlit Community Cloud.
4. Click **Create app** or **New app**.
5. Connect the GitHub repository.
6. Set the main file path to:

```text
app.py
```

7. Deploy the app.
8. Open the generated public URL and confirm the app loads.
9. Paste the deployed URL into `PUBLIC_URL.txt`.
10. Submit both the public URL and `JobPilot_Final_Submission.zip`.

## Expected Public URL Format

The deployed URL will usually look similar to:

```text
https://your-app-name.streamlit.app
```

## Important Notes

- The deployed app must remain public and reachable during grading.
- Do not deploy from the full local project folder if it contains `.venv/`, old zip files, or raw 47GB dumps.
- Deploy from `submission/` or from a GitHub repository that mirrors `submission/`.
- The app can run without `sentence-transformers`; it defaults to TF-IDF retrieval for reliable cloud deployment.
- Greenhouse live fetching requires outbound internet from the hosting platform. If a Greenhouse token fails, the app logs the failure and keeps running.

## Optional: Enable MiniLM Embeddings

For a heavier deployment that uses sentence-transformer embeddings, add this dependency back to `requirements.txt`:

```text
sentence-transformers>=2.7
```

Then set this environment variable in the deployment platform:

```text
JOBPILOT_USE_SENTENCE_TRANSFORMERS=1
```
