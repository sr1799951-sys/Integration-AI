# Kavach-Net – Backend Development

## 1. Project Overview

Kavach-Net (BholBharath) is a cybercrime complaint management and identifier analysis project.

The backend is developed using Python and Flask. It connects the frontend with the database and provides APIs for complaint management, identifier extraction, validation, and data processing.

The system extracts potentially relevant identifiers such as phone numbers, UPI IDs, and bank account numbers from complaint descriptions. These identifiers can later support fraud-link analysis and graph-based investigation by the AI/ML module.

## 2. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Backend framework and API development |
| Flask-CORS | Frontend-backend communication |
| Flask-SQLAlchemy | Database integration and ORM |
| SQLite | Database storage |
| Pandas | CSV data processing |
| Regular Expressions | Identifier extraction and validation |
| HMAC-SHA256 | Secure identifier hashing |

## 3. Project Structure

```text
Kavach/
│
├── .gitignore
├── README.md
├── venv/
│
└── backend/
    ├── app/
    │   ├── routes/
    │   │   ├── __init__.py
    │   │   └── complaints.py
    │   │
    │   ├── services/
    │   │   ├── __init__.py
    │   │   ├── complaint_identifier_service.py
    │   │   ├── identifier_extractor.py
    │   │   ├── data_processor.py
    │   │   ├── data_validator.py
    │   │   └── identifier_normalizer.py
    │   │
    │   ├── utils/
    │   │   ├── __init__.py
    │   │   └── cleaning.py
    │   │
    │   ├── __init__.py
    │   ├── extensions.py
    │   └── models.py
    │
    ├── datasets/
    │   ├── synthetic_complaints.csv
    │   ├── test_complaint.csv
    │   ├── processed_complaints.csv
    │   ├── validated_complaints.csv
    │   └── normalized_complaints.csv
    │
    ├── instance/
    │   └── backups/
    │
    ├── scripts/
    │   ├── migrate_db.py
    │   ├── check_complaints.py
    │   └── inspect_database.py
    │
    ├── run.py
    └── requirements.txt
```

## 4. Backend Functionalities

### 4.1 Flask Application
- Initializes the Flask application.
- Configures CORS for frontend communication.
- Initializes the SQLAlchemy database connection.
- Registers the complaint API routes.
- Provides a root endpoint to check backend availability.

### 4.2 Complaint Management APIs
The backend supports:
- Creating new complaints.
- Retrieving complaint records.
- Updating existing complaints.
- Deleting complaints.
- Searching and filtering complaints.
- Pagination of complaint records.
- Validating incoming complaint data.
- Detecting duplicate complaint references.

### 4.3 Database Integration
The backend uses SQLite with Flask-SQLAlchemy.

Main database tables:

**Complaints**
- id
- complaint_ref
- incident_date
- description
- amount_lost
- status
- created_at

**Extracted Identifiers**
- id
- complaint_id
- identifier_type
- normalized_value
- masked_value
- identifier_hash
- created_at

The extracted identifiers table is connected to complaints through a foreign key relationship.

A complaint deletion also removes its associated extracted identifier records through the configured cascade relationship.

### 4.4 Identifier Extraction and Processing

The backend extracts three main identifier types:

1. Phone numbers
2. UPI IDs
3. Bank account numbers

Processing includes:
- Extracting identifiers using regular expressions.
- Normalizing extracted values.
- Masking identifiers for safer display.
- Generating HMAC-SHA256 hashes.
- Avoiding duplicate identifier records within a complaint.
- Associating extracted identifiers with their complaint records.

The hash key is stored as a Windows environment variable named `KAVACH_HASH_KEY`. It must remain consistent wherever matching hashes are required.

### 4.5 CSV Data Processing

The backend includes a CSV processing pipeline using Pandas.

**Stage 1 – Data Processing**
- Reads synthetic complaint records.
- Extracts phone numbers, UPI IDs, and bank account numbers.
- Saves the results into `processed_complaints.csv`.

**Stage 2 – Data Validation**
- Validates extracted phone numbers.
- Validates UPI identifiers.
- Validates bank account identifiers.
- Adds validation-result columns.
- Saves the output into `validated_complaints.csv`.

**Stage 3 – Identifier Normalization**
- Removes unnecessary characters.
- Standardizes phone numbers.
- Converts UPI identifiers into lowercase.
- Normalizes bank account numbers.
- Removes duplicate values within the processed fields.
- Saves the final output into `normalized_complaints.csv`.

### 4.6 Database Maintenance
The backend includes:
- Database inspection utilities.
- Complaint record checking utilities.
- A backup-based database migration script.
- Database integrity verification.

## 5. Environment Setup

### Step 1 – Install Python

Install Python 3.12 or another compatible Python version.

Verify installation:

```powershell
python --version
```

### Step 2 – Open the Project Folder

Open the main `Kavach` folder in VS Code.

### Step 3 – Create a Virtual Environment

Run this command from the main project folder:

```powershell
python -m venv venv
```

### Step 4 – Activate the Virtual Environment

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 5 – Navigate to Backend

```powershell
cd backend
```

### Step 6 – Install Dependencies

```powershell
pip install -r requirements.txt
```

## 6. Secret Key Configuration

The backend uses `KAVACH_HASH_KEY` for HMAC-SHA256 identifier hashing.

Configure this as an environment variable on the development machine.

Do not hardcode the key in Python files or commit it to GitHub.

Keep the key consistent across environments that need to generate matching hashes. Configure it securely rather than including its value in this README.

## 7. Running the Backend

From the `backend` directory, run:

```powershell
python run.py
```

The Flask backend runs locally at:

`http://127.0.0.1:5000/`

The root endpoint returns a JSON response indicating that the backend is running.

## 8. Testing the APIs

Use Postman to test the backend APIs.

The main complaint API supports:
- POST – Create a complaint.
- GET – Retrieve complaint records.
- PUT – Update a complaint.
- DELETE – Delete a complaint.

The complaint routes also support validation, duplicate checking, searching, and filtering.

The root endpoint can be tested using:

`GET http://127.0.0.1:5000/`

## 9. Running the CSV Processing Pipeline

Run these commands from the `backend` directory, with the virtual environment activated.

**Step 1 – Process the dataset**

```powershell
python -m app.services.data_processor
```

**Step 2 – Validate the extracted identifiers**

```powershell
python -m app.services.data_validator
```

**Step 3 – Normalize the identifiers**

```powershell
python -m app.services.identifier_normalizer
```

The generated CSV files are saved in the `datasets` directory.

## 10. Database Migration and Inspection

Run the migration script from the `backend` directory:

```powershell
python scripts/migrate_db.py
```

Inspect database tables:

```powershell
python scripts/inspect_database.py
```

Check complaint records:

```powershell
python scripts/check_complaints.py
```

Use synthetic development data when testing these utilities.

## 11. Security and Data Handling

- Keep `KAVACH_HASH_KEY` confidential.
- Do not upload secret configuration or database backups to public repositories.
- Keep the local SQLite database out of version control.
- Use synthetic data for development and testing.
- Avoid exposing normalized identifiers and hash values through public API responses.
- Mask identifiers when displaying them.

## 12. Integration with Other Project Modules

**Frontend Development**
The frontend communicates with the backend through REST APIs to submit complaints and retrieve complaint information.

**Database and Data Processing**
The backend integrates the database structures and processing utilities developed for complaint storage, extraction, validation, and normalization.

**AI/ML and Graph Analysis**
The extracted and normalized identifiers can support later graph-based analysis, including identifying shared identifiers and suspicious relationships between complaints.

## 13. Current Backend Development Scope

The backend implementation includes:
- Flask application setup.
- Complaint API development.
- SQLite database integration.
- Complaint CRUD operations.
- Complaint validation.
- Identifier extraction and processing.
- Identifier masking and hashing.
- CSV processing, validation, and normalization.
- Database migration and inspection utilities.

**Project:** Kavach-Net (BholBharath)  
**Module:** Backend Development  
**Primary Language:** Python#   I n t e g r a t i o n - A I  
 
## Backend + AI engine integration

See [INTEGRATION_NOTES.md](INTEGRATION_NOTES.md) for setup, API payloads,
transaction endpoint format, test commands, and deployment/security notes.
#   I n t e g r a t i o n - A I  
 