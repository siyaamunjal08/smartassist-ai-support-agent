# SmartAssist AI — Intelligent Customer Support Agent

## Run the UI locally

Set the backend API URL for the Streamlit app with `SMARTASSIST_API_URL` (defaults to `http://127.0.0.1:8000`). The backend remains the only place that uses Azure credentials or model calls.

```powershell
python -m pip install -e .[dev]
$env:SMARTASSIST_API_URL = 'http://127.0.0.1:8000'
python -m uvicorn smartassist_ai_support_agent.api:create_app --factory --reload
python -m streamlit run src/smartassist_ai_support_agent/ui.py
```

## Manual checklist

- [ ] Start a new chat and confirm the conversation ID is visible and stable.
- [ ] Resume an existing conversation with the saved conversation ID.
- [ ] Ask a knowledge question and verify citations show source title and section.
- [ ] Check a valid ticket ID and verify the safe status summary only.
- [ ] Request human help and confirm the response shows a pending human review reference.
- [ ] Turn the backend off and confirm the UI shows a friendly offline state.

## Configuration

- `SMARTASSIST_API_URL` — base URL for the FastAPI backend used by Streamlit.

Do not store credentials in the UI or browser-side code. Azure and model access remain in the backend only.
