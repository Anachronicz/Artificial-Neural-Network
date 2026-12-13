# Kundrathur Municipal Solid Waste – Decision Support System

A full-stack **Decision Support System (DSS)** for municipal solid waste management in **Kundrathur**, built with Flask and Material Dashboard 2. The system ingests waste collection spreadsheets, stores them in a database, visualises trends on a real-time dashboard, and produces **ANN-based forecasts** for future waste generation.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    UI Layer (Creative Tim)               │
│   Sidebar │ Dashboard │ Tables │ Upload │ DSS            │
├──────────┬──────────────────────────────────────────────┤
│  Auth    │           Application Layer (Flask)           │
│ (Login/  │  routes.py → predict_worker.py → ANN Model   │
│  Signup) │                                               │
├──────────┴──────────────────────────────────────────────┤
│                Data Layer (SQLAlchemy)                    │
│        SQLite (dev) ←→ PostgreSQL/PostGIS (prod)         │
└──────────────────────────────────────────────────────────┘
```

## Features

| Page | Description |
|------|-------------|
| **Dashboard** | KPI cards (total waste, records, wards), Chart.js trend & distribution charts |
| **Tables** | Paginated, filterable historical waste collection records |
| **Upload** | Drag-and-drop `.xlsx` upload with Pandas validation and DB ingestion |
| **DSS** | ANN forecast interface with Leaflet choropleth map and results table |
| **Login / Register** | Session-based auth with PBKDF2 password hashing |

## Install on Windows (recommended)

1. Download **`KundrathurDSS-Setup-1.0.2.exe`** from the
   [Releases page](https://github.com/Anachronicz/DSS_for_MSWM/releases/latest).
2. Double-click it. That's all: it installs (no questions, no administrator rights), creates a
   **Kundrathur MSW DSS** shortcut on the desktop and in the Start menu, and opens the DSS in
   your browser. Python and all libraries are bundled.
3. Next time, just double-click the desktop shortcut. A green bin icon in the system tray
   (next to the clock) shows the DSS is running; right-click it → *Quit* to stop it.

> **"Windows protected your PC"?** The installer is not code-signed yet, so SmartScreen may
> warn the first time you run the downloaded setup. Click **More info → Run anyway**.
> After installation the shortcut starts Python's own signed `pythonw.exe`, which Windows
> does not block.

Your data (accounts, uploads, database) lives in `%LOCALAPPDATA%\KundrathurDSS`.
The installer ships a starter database with the Kundrathur ward, collection and LCA
scenario data (sanitary-worker names removed). Register a new account on first start.

### Building the installer

```powershell
# one-time: install Inno Setup 6 (https://jrsoftware.org/isdl.php) and Python 3.11 64-bit
python -m venv venv
venv\Scripts\activate
pip install -r requirements-desktop.txt
python desktop\export_seed_db.py   # creates desktop\seed.sqlite3 from PostgreSQL (not kept in git)
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -Version 1.0.2
# -> dist\KundrathurDSS-Setup-1.0.2.exe
```

Set `SIGN_PFX` / `SIGN_PFX_PASSWORD` before building to code-sign the setup and remove the
SmartScreen warning.

## Run from source

### Local development

```bash
git clone https://github.com/Anachronicz/DSS_for_MSWM.git
cd DSS_for_MSWM
python -m venv venv          # Python 3.11, 64-bit
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.sample .env        # then fill in your PostgreSQL settings
python run.py
```

Without PostgreSQL you can point the app at the starter database instead:
`set DATABASE_URL=sqlite:///desktop/seed.sqlite3` before `python run.py`.

Open http://localhost:5000 → register an account → start using the DSS.

## Project Structure

```
DSS_for_MSWM/
├── apps/
│   ├── __init__.py            # App factory
│   ├── config.py              # Configuration (env-driven)
│   ├── predict_worker.py      # Pure-NumPy ANN inference
│   ├── authentication/        # Login / Register / Logout
│   │   ├── forms.py
│   │   ├── models.py
│   │   ├── routes.py
│   │   └── util.py
│   ├── home/                  # Dashboard, Tables, Upload, DSS
│   │   └── routes.py
│   ├── static/assets/         # Material Dashboard CSS/JS/Fonts
│   └── templates/
│       ├── layouts/           # base.html, base-fullscreen.html
│       ├── includes/          # sidebar, navigation, footer, etc.
│       ├── accounts/          # login.html, register.html
│       └── home/              # index, tables, upload, dss, errors
├── models/                    # ANN model (.h5) + encoders (.pkl)
├── media/uploads/             # Uploaded .xlsx files
├── desktop/                   # Windows launcher, icon, starter-DB export
├── installer/                 # build.ps1 + Inno Setup script
├── requirements-desktop.txt   # extra packages for the Windows app
├── requirements.txt
├── .env.sample
├── .gitignore
└── run.py                     # Entry point
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DEBUG` | `True` | Enable/disable debug mode |
| `SECRET_KEY` | auto | Flask secret key |
| `DB_ENGINE` | — | `postgresql` for production |
| `DB_HOST` | — | Database host |
| `DB_NAME` | — | Database name |
| `DB_USERNAME` | — | Database user |
| `DB_PASS` | — | Database password |
| `DB_PORT` | — | Database port |

When `DB_ENGINE` is not set, the app falls back to **SQLite** automatically.

## Technology Stack

- **Backend**: Flask 2.2, SQLAlchemy, Flask-Login, Flask-Migrate
- **Frontend**: Material Dashboard 2 (Bootstrap 5), Chart.js, Leaflet
- **ML Inference**: Pure NumPy (no TensorFlow dependency)
- **Database**: SQLite (dev) / PostgreSQL + PostGIS (prod)
- **Deployment**: Windows installer (embedded Python, Waitress, Inno Setup)

## License

This project is developed for academic research at the Department of Civil Engineering, CIT.
