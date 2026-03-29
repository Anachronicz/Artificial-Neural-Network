# -*- encoding: utf-8 -*-
"""Home Blueprint – Initialisation."""
from flask import Blueprint

blueprint = Blueprint(
    'home_blueprint',
    __name__,
    url_prefix=''
)
