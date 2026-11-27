# Kavach-Net backend + AI engine integration

The Flask backend and the `KavachEngine` package are integrated in this source tree.
The engine remains a Python module independent of the database; the Flask service
is the only layer that converts persisted rows into engine input.

## Integration path

1. `POST /api/complaints` persists the complaint and extracted identifiers.
2. `POST /api/transactions` persists canonical transaction endpoints as strings,
   such as `UPI:sender@sampleupi` and `BANK_ACCOUNT:123456789`.
3. `backend/app/services/ai_analysis_service.py` loads the saved records.
4. `transaction_adapter.py` converts canonical endpoint strings to typed engine
   endpoint objects (`{"type": "UPI", "id": "sender@sampleupi"}`).
5. `KavachEngine.analyze()` runs the detection modules and returns a JSON-safe
   result through `POST /api/ai/analyze`.

## Setup (Windows PowerShell)

From the repository root, activate your project's virtual environment and install
backend dependencies:

```powershell
python -m pip install -r backend/requirements.txt
```

Complaint identifier hashing requires a private environment secret. Set it in the
same PowerShell session before starting Flask (use a long random value; do not
commit it or send it to the frontend):

```powershell
$env:KAVACH_HASH_KEY = "replace-with-a-long-random-secret"
cd backend
python run.py
```

If you already have a `KAVACH_HASH_KEY`, keep using that value so complaint
identifier hashes remain consistent. The AI analysis endpoint itself reads saved
records and does not need the key to run.

## API

### Run AI analysis

```http
POST /api/ai/analyze
```

No request body is required. It analyzes all currently stored complaints and
transactions and returns `result.summary`, `result.alerts`,
`result.provisional_alerts`, `result.campaign_extension_assessments`, and module
`result.diagnostics`.

### Save a transaction

```http
POST /api/transactions
Content-Type: application/json
```

```json
{
  "transaction_ref": "TX-DEMO-001",
  "source": "UPI:sender@sampleupi",
  "destination": "UPI:receiver@sampleupi",
  "amount": 500,
  "timestamp": "2026-11-27T10:30:00"
}
```

Supported endpoint prefixes are `UPI`, `BANK_ACCOUNT`, `PHONE`, and `DEVICE`.
`BANK` is also accepted as a legacy alias and canonicalized to `BANK_ACCOUNT`
when saved. Invalid endpoint types and identical canonical source/destination
entities are rejected by the transaction API. Offset-aware timestamps are
normalized to UTC before storage. Use a distinct transaction reference for each
transaction. Editing a complaint description refreshes its extracted identifiers
so analysis does not retain identifiers from the old text.

## Validation and tests

Run backend tests from the repository root:

```powershell
python -m pytest backend/tests -v
```

The integration tests use an in-memory SQLite database and verify that persisted
transaction rows reach the engine, that typed endpoint conversion works, and
that two complaint paths reaching a common transaction sink produce a Ghost-Link
finding.

## Important deployment notes

- Findings are investigative leads, not proof of fraud; human review is required.
- The analysis endpoint currently analyzes the full stored dataset and does not
  implement authentication/authorization. Protect it before exposing the backend
  outside a trusted development environment, and consider pagination or an
  analysis job for large datasets.
- Do not ship `.venv`, `backend/instance/*.db`, secrets, or local IDE state.
