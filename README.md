\# Kavach-Net — AI-Powered Cybercrime Detection



Kavach-Net is an AI-powered cybercrime analysis platform designed to help identify suspicious relationships between complaints, transactions, and shared identifiers.



The project combines a Flask web application with an AI detection engine and a web-based dashboard.



\## Features



\- Complaint registration and management

\- Transaction registration and analysis

\- Identifier extraction and normalization

\- Graph-based relationship analysis

\- Shared entity detection

\- Ghost-Link detection

\- Fraud pattern and campaign analysis

\- AI-generated alerts for human review

\- Web dashboard for viewing analysis results

\- Synthetic datasets for testing and demonstration



> \*\*Important:\*\* AI-generated findings are investigative leads, not proof of fraud. All findings require appropriate human review.



\## Project Structure



```text

KavachNet\_Full\_Backend\_AI\_Integrated/

├── ai\_engine/                  # AI detection and graph analysis

├── backend/

│   ├── app/                    # Flask application, routes and services

│   ├── datasets/                # Synthetic sample datasets

│   ├── tests/                   # Backend integration tests

│   └── requirements.txt          # Backend dependencies

├── frontend/

│   ├── index.html               # Web dashboard

│   ├── styles.css               # Dashboard styling

│   └── app.js                   # Frontend logic

├── requirements.txt              # Project dependencies

├── run.py                       # Application launcher

├── FULL\_INTEGRATION\_SUMMARY.md

├── INTEGRATION\_NOTES.md

└── README.md

```



\## Requirements



Before running the project, install:



\- Python 3.11 or a compatible supported Python version

\- Git

\- pip



\## Installation



\### 1. Clone the repository



```powershell

git clone https://github.com/sr1799951-sys/Integration-AI.git

```



\### 2. Open the project folder



```powershell

cd Integration-AI

```



\### 3. Create a virtual environment



```powershell

python -m venv .venv

```



\### 4. Activate the virtual environment



For Windows PowerShell:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



If PowerShell blocks activation, run:



```powershell

Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

```



Then activate the environment again.



\### 5. Install dependencies



```powershell

python -m pip install --upgrade pip

pip install -r requirements.txt

```



If the backend has additional dependencies not included in the root requirements file, install them with:



```powershell

pip install -r backend\\requirements.txt

```



\## Configuration



Kavach-Net uses a stable `KAVACH\_HASH\_KEY` for identifier hashing.



Configure this key using the environment configuration expected by the application before running it.



For the current PowerShell session, you can set it with:



```powershell

$env:KAVACH\_HASH\_KEY = "YOUR\_PRIVATE\_STABLE\_SECRET\_KEY"

```



Use a strong, private key and keep it consistent between application runs. Changing the key may prevent previously hashed identifiers from matching.



\*\*Never commit your actual secret key, `.env` file, database, or database backups to GitHub.\*\*



\## Running the Application



From the project root, with the virtual environment activated, run:



```powershell

python run.py

```



The launcher starts the Flask backend and opens the Kavach-Net dashboard in your browser.



If the browser does not open automatically, visit:



\*\*http://127.0.0.1:5000\*\*



The backend health endpoint is:



\*\*http://127.0.0.1:5000/api/health\*\*



Keep the terminal running while using the application. Press `Ctrl + C` in the terminal to stop the server.



\## Using the Dashboard



1\. Start the application using `python run.py`.

2\. Open the dashboard in your browser.

3\. Confirm that the backend status shows \*\*Backend Online\*\*.

4\. Register complaints and transactions, or use the available synthetic sample data.

5\. Run AI analysis to generate graph-based findings and alerts.

6\. Review the results in the dashboard.



AI findings should be treated as supporting evidence for investigation and not as automatic conclusions.



\## Running Tests



From the project root:



```powershell

python -m pytest

```



To run backend tests specifically:



```powershell

python -m pytest backend\\tests

```



\## Troubleshooting



\### Backend is offline



\- Make sure the virtual environment is activated.

\- Confirm that the application was started using `python run.py`.

\- Check the terminal for Flask errors.

\- Verify that port `5000` is not being used by another application.



\### Missing Python packages



Run:



```powershell

pip install -r requirements.txt

```



If necessary, also install:



```powershell

pip install -r backend\\requirements.txt

```



\### Identifier matching changes between runs



Ensure that `KAVACH\_HASH\_KEY` is configured consistently. Do not generate a new key every time you start the application.



\### Git reports local database or secret files



The `.gitignore` file excludes local environment files, databases, backups, and non-synthetic complaint datasets. Keep private or real complaint data out of the public repository.



\## Technology Stack



\- Python

\- Flask

\- NetworkX

\- SQLAlchemy

\- JavaScript

\- HTML

\- CSS

\- Graph-based AI analysis



\## Repository



GitHub: https://github.com/sr1799951-sys/Integration-AI



\## Disclaimer



Kavach-Net is a prototype and investigative support platform. It does not replace law enforcement procedures, professional investigation, or human decision-making. Use synthetic data for demonstrations and testing unless appropriate authorization and privacy safeguards are in place.



