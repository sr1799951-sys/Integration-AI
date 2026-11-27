# Full Kavach-Net backend + AI engine integration

This source package merges the backend and AI engine integration into one
project tree. It is intended to be extracted over the existing project source
folder; local virtual environments and database files are intentionally omitted.

## What is integrated

- Flask app factory registers complaint, transaction, and AI analysis routes and
  supports test configuration for isolated in-memory SQLite tests.
- The AI analysis service loads complaints, extracted identifiers, and saved
  transactions from the backend database and passes engine-compatible records
  to the single `AIService` engine instance.
- A database/API-to-engine adapter converts canonical transaction endpoints
  (`TYPE:identifier`) into the typed endpoint objects required by `KavachEngine`.
- Transaction creation validates endpoint types and canonical source/destination
  equality before saving; `BANK` is normalized to `BANK_ACCOUNT`; timezone
  offsets are normalized to UTC before SQLite storage.
- Updating a complaint description refreshes extracted identifiers so the graph
  does not retain identifiers from the old complaint text.
- Model timestamp defaults use explicit UTC time while retaining naive values
  for the existing SQLite `DateTime` columns.
- Root requirements are UTF-8 (the supplied root file was UTF-16 with NUL
  bytes), and backend requirements list the engine dependencies.
- Integration notes document setup, API payloads, tests, and deployment safety.

## Validation performed

- **16 backend/engine tests passed** using an in-memory SQLite database,
  including the complaint create/update API, transaction API, AI analysis API,
  endpoint validation, and a two-complaint common-sink Ghost-Link scenario.
- Python compile check passed for `backend/app`, `backend/ai_engine`, and
  `backend/tests`.

## Apply and run

1. Extract this ZIP into the existing `BholBharath-KavachNet` project folder
   and allow source files to merge/overwrite.
2. Keep your current `.venv` and `backend/instance/kavach.db`; neither is in the
   archive.
3. In PowerShell, activate your venv, install any missing backend packages, set
   your existing `KAVACH_HASH_KEY`, and start the backend from `backend`:

   ```powershell
   python -m pip install -r backend/requirements.txt
   $env:KAVACH_HASH_KEY = "your-existing-secret"
   cd backend
   python run.py
   ```
4. From the project root, run the tests:

   ```powershell
   python -m pytest backend/tests -v
   ```

AI findings remain investigative leads and require human review. Protect the AI
analysis endpoint with authentication/authorization before exposing it outside
a trusted development environment.
