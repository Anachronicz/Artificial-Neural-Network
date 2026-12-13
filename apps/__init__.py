# -*- encoding: utf-8 -*-
"""
Kundrathur Municipal Waste DSS – Application Factory
=====================================================
Creates and configures the Flask app, registers extensions, blueprints,
and the database lifecycle hooks.
"""

import os
from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from importlib import import_module

db = SQLAlchemy()
login_manager = LoginManager()


def register_extensions(app):
    """Initialise SQLAlchemy and Flask-Login."""
    db.init_app(app)
    login_manager.login_view = "authentication_blueprint.login"
    login_manager.init_app(app)


def register_blueprints(app):
    """Import and register all application blueprints."""
    for module_name in ("authentication", "home"):
        module = import_module(f"apps.{module_name}.routes")
        app.register_blueprint(module.blueprint)


def configure_database(app):
    """Create tables and register teardown hook."""
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            print("> Error: DBMS Exception: " + str(e))
            basedir = os.getenv("DSS_DATA_DIR") or os.path.abspath(os.path.dirname(__file__))
            app.config["SQLALCHEMY_DATABASE_URI"] = (
                "sqlite:///" + os.path.join(basedir, "db.sqlite3")
            )
            print("> Fallback to SQLite ")
            db.create_all()

    @app.teardown_request
    def shutdown_session(exception=None):
        db.session.remove()


def create_app(config):
    """Application factory."""
    app = Flask(__name__)
    app.config.from_object(config)

    register_extensions(app)
    register_blueprints(app)
    configure_database(app)

    return app
