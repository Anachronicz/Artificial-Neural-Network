# -*- encoding: utf-8 -*-
"""Authentication Blueprint – Initialisation."""
from flask import Blueprint

blueprint = Blueprint(
    'authentication_blueprint',
    __name__,
    url_prefix=''
)
