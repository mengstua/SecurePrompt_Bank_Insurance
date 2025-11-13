# SecurePrompt

## Prompt Scrubber & Audit Streamlit App

This repository contains a Streamlit-based application for:

- Scrubbing/anonymizing user prompts (preserving placeholders where requested).
- Classifying and optionally training models offline for prompt classification/scrubbing.
- Interfacing with multiple LLM providers via lightweight wrappers.
- Producing auditable processing logs for compliance and review.

The app was intentionally written to lazy-load heavy dependencies (TensorFlow/Keras, Presidio, Google client libs) so the UI starts quickly and only loads optional libraries when relevant features are used.

---

## Project structure

Below is the current, minimal project tree for this workspace (top-level files and commonly-used artifacts):

```
UseCaseING0_1/
├─ app.py                 # main Streamlit app entrypoint (do not name this streamlit.py)
├─ ml_predict.py          # ML training/prediction and DynamicScrubber (lazy imports)
├─ MongoDB_1.py           # logging helper (MongoDB + JSONL fallback)
├─ gg_client.py           # defensive Google provider wrapper (optional)
├─ README.md              # this file
├─ requirements.txt?      # optional (may not exist yet)
├─ venv/                  # local virtual environment (not committed)
└─ runtime artifacts (created by the app)
	 ├─ .auth.json          # file-backed admin credentials (created on first admin set)
	 ├─ local_processing_logs.jsonl
	 ├─ training.log
	 ├─ training.pid
	 └─ model artifacts (.joblib, saved models) — created when you train
```

Note: The workspace previously contained `streamlit.py` (the app code), which caused a name collision with the installed Streamlit package; the app code was moved to `app.py` to avoid that problem. Keep the entrypoint filename distinct from installed package names.

---

## Prerequisites

- Python 3.8+ (3.10/3.11/3.12 are commonly used). The project was run and tested in a venv on Windows.
- Streamlit (install below).
- Optional: provider-specific client libraries (OpenAI, google-generativeai), Presidio, TensorFlow/Keras if you plan to use those paths.

### Recommended (Windows)

Create and activate a virtual environment before installing packages:

Windows (cmd.exe):

```
python -m venv venv
venv\Scripts\activate
```

Windows (PowerShell):

```
python -m venv venv
& .\venv\Scripts\Activate.ps1
```

Install Streamlit (and any other packages you need):

```
pip install streamlit
# Optional: pip install -r requirements.txt
```

If a `requirements.txt` exists in the repo, prefer using it. If not, the app will still run for UI-only flows after installing Streamlit; optional features that import heavy libs will fail until those libs are installed.

---

## How to run the app

Run Streamlit using the venv Python and the provided entrypoint `app.py`.

Windows (cmd.exe):

```
venv\Scripts\python.exe -m streamlit run app.py
```

Windows (PowerShell):

```
& .\venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

Open the printed URL (usually http://localhost:8501) in your browser.

---

## Important troubleshooting notes

- Filename shadowing: Do NOT name the app file `streamlit.py` (or name any module the same as an installed package). A local file named `streamlit.py` will shadow the installed package and produce errors such as:

	"partially initialized module 'streamlit' has no attribute 'set_page_config'"

	If you encounter that, rename or remove the local `streamlit.py` and use `app.py` instead.

- Missing optional dependencies: The app lazy-loads optional libraries. If you trigger a feature that requires an optional package and see ImportError / ModuleNotFoundError, install the missing package or avoid that feature until installed.

---

## Admin & authentication

- The app provides a simple file-backed admin system. When you set an admin password via the UI the first time, `.auth.json` is created in the project root.
- Passwords are stored as PBKDF2-HMAC hashes (local-only). To reset admin access, delete `.auth.json` and re-create credentials in the UI.

Security note: this file-based auth is intended for local/dev use. For production deployments, use a proper authentication provider.

---

## Logs and auditing

- `local_processing_logs.jsonl` is appended with structured JSON events for processing and audit.
- `MongoDB_1.py` provides an optional Mongo-backed logger and falls back to JSONL if Mongo is not configured.
- Use the logs for review, compliance, or to import into an external logging/analytics pipeline.

---

## Development notes

- `ml_predict.py` contains the ML logic and a `DynamicScrubber` which is cached in Streamlit's session state. This reduces initialization overhead.
- Avoid import-time side effects in top-level modules: heavy library imports are deferred to runtime functions to keep the UI responsive.
- Provider wrappers (OpenAI, Google via `gg_client.py`) are defensive — missing client libraries will only error when you try to call that provider.

Edge-cases to be mindful of:

1. Empty or malformed inputs from users — the UI attempts to validate inputs before sending them to provider wrappers.
2. Large models or slow network calls — training and provider calls are designed to be offloaded or run with timeouts where applicable.
3. Permission files and disk space — ensure the app has write access to create logs and training artifacts.

---

## Common tasks you might want me to do next

- Start the Streamlit server and capture the full startup log here so we can verify the app boots.
- Create a minimal `requirements.txt` reflecting the packages used in this workspace.
- Add a simple test that exercises the app's non-UI scrubbing logic in `ml_predict.py`.

If you want me to run the app now, tell me which shell to use (cmd.exe or PowerShell) and I will start it and return the console output and any tracebacks.

---

## License

No license file is present in the repository. Add a LICENSE if you plan to publish or share widely.

---

Summary: `streamlit_app.py` is the entrypoint. Keep the filename distinct from installed packages, install Streamlit in a venv, and run the app with `python -m streamlit run app.py`.
# SecurePrompt

This project contains a Streamlit app that scrubs prompts, calls an LLM (OpenAI), and classifies text sensitivity.

Quick setup:

1. Activate venv:

```powershell
& .\venv\Scripts\Activate.ps1
```

2. Install requirements (if you have a requirements.txt):

```powershell
python -m pip install -r requirements.txt
```

3. Train models (runs outside Streamlit):

```powershell
python tools\train_and_select.py --data-dir train_data
```

4. Run the app:

```powershell
streamlit run streamlit_app.py
```
