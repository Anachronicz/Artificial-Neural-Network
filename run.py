# -*- encoding: utf-8 -*-
"""
Kundrathur Municipal Waste DSS – Application Entry Point
=========================================================
Starts the Flask application with configuration loaded from environment
variables. Uses Gunicorn in production and the built-in dev server locally.
"""

import os
from sys import exit

# Load .env BEFORE importing the config: apps.config reads the environment
# at import time, so loading it later silently ignored the DB settings.
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

from flask_migrate import Migrate
from flask_minify import Minify

from apps.config import config_dict
from apps import create_app, db


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DEBUG = os.getenv('DEBUG', 'False') == 'True'
get_config_mode = 'Debug' if DEBUG else 'Production'

try:
    app_config = config_dict[get_config_mode.capitalize()]
except KeyError:
    exit('Error: Invalid <config_mode>. Expected values [Debug, Production]')

app = create_app(app_config)
Migrate(app, db)

if not DEBUG:
    Minify(app=app, html=True, js=False, cssless=False)

if DEBUG:
    app.logger.info('DEBUG            = ' + str(DEBUG))
    app.logger.info('DBMS             = ' + app_config.SQLALCHEMY_DATABASE_URI)
    app.logger.info('ASSETS_ROOT      = ' + app_config.ASSETS_ROOT)

if __name__ == "__main__":
    app.run(host=os.getenv('HOST', '127.0.0.1'), port=int(os.getenv('PORT', '5000')))
