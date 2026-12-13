# -*- encoding: utf-8 -*-
"""
Kundrathur Municipal Waste DSS – Configuration
===============================================
Centralised configuration loaded from environment variables.
Falls back to SQLite when no relational DBMS credentials are supplied.
"""

import os
import secrets

# Optional writable data folder (used by the Windows desktop build, where the
# install folder under Program Files is read-only).
DATA_DIR = os.getenv('DSS_DATA_DIR')


class Config(object):
    """Base configuration."""

    basedir = os.path.abspath(os.path.dirname(__file__))

    # Static assets root (can be overridden for CDN in production)
    ASSETS_ROOT = os.getenv('ASSETS_ROOT', '/static/assets')

    # Flask secret key – auto-generated when not provided
    SECRET_KEY = os.getenv('SECRET_KEY', None)
    if not SECRET_KEY:
        SECRET_KEY = secrets.token_hex(32)

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File upload settings
    UPLOAD_FOLDER = (os.path.join(DATA_DIR, 'uploads') if DATA_DIR
                     else os.path.join(basedir, '..', 'media', 'uploads'))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

    # Database credentials from environment
    DB_ENGINE   = os.getenv('DB_ENGINE',   None)
    DB_USERNAME = os.getenv('DB_USERNAME', None)
    DB_PASS     = os.getenv('DB_PASS',     None)
    DB_HOST     = os.getenv('DB_HOST',     None)
    DB_PORT     = os.getenv('DB_PORT',     None)
    DB_NAME     = os.getenv('DB_NAME',     None)

    USE_SQLITE = True

    # A full SQLAlchemy URL wins over the individual DB_* settings
    DATABASE_URL = os.getenv('DATABASE_URL', None)
    if DATABASE_URL:
        SQLALCHEMY_DATABASE_URI = DATABASE_URL
        USE_SQLITE = False
    elif DB_ENGINE and DB_NAME and DB_USERNAME:
        try:
            SQLALCHEMY_DATABASE_URI = '{}://{}:{}@{}:{}/{}'.format(
                DB_ENGINE, DB_USERNAME, DB_PASS, DB_HOST, DB_PORT, DB_NAME
            )
            USE_SQLITE = False
        except Exception as e:
            print('> Error: DBMS Exception: ' + str(e))
            print('> Fallback to SQLite ')

    if USE_SQLITE:
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(DATA_DIR or basedir, 'db.sqlite3')


class ProductionConfig(Config):
    """Production overrides."""
    DEBUG = False
    SESSION_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_DURATION = 3600


class DebugConfig(Config):
    """Development overrides."""
    DEBUG = True


config_dict = {
    'Production': ProductionConfig,
    'Debug':      DebugConfig,
}
