# MedBlitz - Medical Prescription and Pharmacy Locator

MedBlitz is a full-stack medical prescription and pharmacy platform. It combines medicine discovery, proximity-based pharmacy lookup, prescription OCR, generic substitution suggestions, doctor review, inventory management, ordering, and role-based administration.

The backend is a FastAPI application. The frontend is a React, TypeScript, and Vite application.

## Features

- Medicine search and nearby pharmacy discovery
- Prescription upload and OCR text extraction
- Generic medicine substitution suggestions
- Doctor assignment and prescription verification workflow
- Pharmacy inventory and sales management
- Patient addresses, cart, checkout, and order tracking
- One-time dispensation and anti-tamper prescription tokens
- Regional and system administration dashboards
- JWT authentication and role-based access control
- Registration OTP delivery through email or Twilio SMS
- SQLite as the default local database

## Roles

| Role | Main capabilities |
| --- | --- |
| Patient | Locate medicines, upload prescriptions, place orders, and track orders |
| Doctor | Review assigned prescriptions and verify or reject them |
| Pharmacy | Manage inventory, process orders, and record dispensations |
| Admin | Manage users, pharmacies, prescriptions, orders, and regional assignments |

## Technology Stack

### Backend

- Python and FastAPI
- SQLAlchemy
- SQLite by default
- Pydantic settings
- JWT authentication
- PyMuPDF, Pillow, and RapidOCR for prescription documents
- Optional SMTP or Twilio registration OTP delivery

### Frontend

- React 19
- TypeScript
- Vite
- Tailwind CSS
- Leaflet maps
- Lucide icons

## Project Structure

### Application Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assests/img/got-sanjay-MEDFIND-diagram-dark.png">
  <img alt="MedBlitz application architecture diagram" src="assests/img/got-sanjay-MEDFIND-diagram.png">
</picture>

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Node.js 20 or newer
- npm

## Backend Setup

Open PowerShell in the project directory:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND
```

Create and activate a virtual environment:

```powershell
python -m venv .medVenv
.\.medVenv\Scripts\Activate.ps1
```

Install Python dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

The application uses `medbliz.db` by default. Oracle settings are represented in the configuration, but the current local database implementation selects SQLite unless `DATABASE_URL` is overridden.

## Frontend Setup

In a separate terminal:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND\frontend
npm install
```

## Running the Application

Start the backend on port 8000:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND
.\.medVenv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Start the frontend on port 5173:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND\frontend
npm run dev
```

Open:

- Frontend: http://localhost:5173
- API documentation: http://localhost:8000/api/v1/docs
- ReDoc: http://localhost:8000/api/v1/redoc
- Health check: http://localhost:8000/health

The Vite development server proxies `/api` and `/static` requests to the backend on port 8000.

## Environment Configuration

Copy `.env.example` to `.env`, then configure only the services you need.

```dotenv
# SMTP registration OTP
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=
SMTP_USE_SSL=false
SMTP_USE_STARTTLS=true

# Twilio SMS registration OTP
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=

# OTP limits
REGISTRATION_OTP_TTL_MINUTES=10
REGISTRATION_OTP_RESEND_SECONDS=60
```

For Gmail, use an app password rather than the account password. In production, set a strong `JWT_SECRET_KEY` in `.env`.

Optional database override:

```dotenv
DATABASE_URL=sqlite:///D:/sanjay/MED_FINDER_LATEST/MEDFIND/medbliz.db
```

## Demo Data

Add clearly labeled synthetic pharmacy and inventory records:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND
.\.medVenv\Scripts\python.exe app\seed_demo_data.py
```

The demo data represents synthetic pharmacies near Perundurai and must not be presented as real pharmacies or verified medical information.

## Account Management

Create an administrator from the command line:

```powershell
.\.medVenv\Scripts\python.exe app\manage_users.py create-admin
```

Reset a doctor password:

```powershell
.\.medVenv\Scripts\python.exe app\manage_users.py reset-doctor-password
```

Check a doctor or administrator login:

```powershell
.\.medVenv\Scripts\python.exe app\manage_users.py check-login
```

## Tests

Run the backend test suite with Python's built-in unittest discovery:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND
.\.medVenv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

Build the frontend for production:

```powershell
cd D:\sanjay\MED_FINDER_LATEST\MEDFIND\frontend
npm run build
```

Preview the frontend production build:

```powershell
npm run preview
```

## Database Notes

- `medbliz.db` is the default local SQLite database.
- Migration scripts are available in `migrations/`.
- `shema.sql` contains an Oracle SQL reference schema.
- Backup database files in the project root are snapshots and should not be used as live databases unless intentionally restored.
- Do not commit real credentials, OTP secrets, Twilio keys, SMTP passwords, or JWT secrets.

## Stopping a Port

If a previous backend process is using port 8000:

```powershell
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

## Disclaimer

MedBlitz is an application prototype for medicine discovery and prescription workflows. It does not replace licensed pharmacists, physicians, emergency services, or professional medical advice.
