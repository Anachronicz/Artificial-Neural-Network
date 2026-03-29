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

## Quick Start

### Local Development (SQLite)

```bash
# 1. Clone and enter the project
cd canned

# 2. Create virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy static assets from the Material Dashboard template
#    (place CSS/JS/fonts/img into apps/static/assets/)

# 5. Copy ANN model files into models/
#    - msw_bottleneck_model.h5
#    - msw_standard_scaler.pkl
#    - msw_ordinal_encoder.pkl

# 6. Run the dev server
python run.py
```

Open http://localhost:5000 → register an account → start using the DSS.

### Docker (Production)

```bash
# Update credentials in docker-compose.yml, then:
docker-compose up --build -d
```

The app will be available at http://localhost:5000.

## Project Structure

```
canned/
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
├── Dockerfile
├── docker-compose.yml
├── gunicorn-cfg.py
├── requirements.txt
├── .env.sample
├── .gitignore
├── .dockerignore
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
- **Deployment**: Docker, Gunicorn

## License

This project is developed for academic research at the Department of Civil Engineering, CIT.
