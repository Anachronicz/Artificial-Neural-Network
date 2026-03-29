# -*- encoding: utf-8 -*-
"""
Authentication – Database Models
=================================
Defines the Users table and Flask-Login loader hooks.
"""

from flask_login import UserMixin
from apps import db, login_manager
from apps.authentication.util import hash_pass


class Users(db.Model, UserMixin):
    """Municipal authority user account."""

    __tablename__ = 'Users'

    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True)
    email    = db.Column(db.String(64), unique=True)
    password = db.Column(db.LargeBinary)

    def __init__(self, **kwargs):
        for prop, value in kwargs.items():
            if hasattr(value, '__iter__') and not isinstance(value, str):
                value = value[0]
            if prop == 'password':
                value = hash_pass(value)
            setattr(self, prop, value)

    def __repr__(self):
        return str(self.username)


@login_manager.user_loader
def user_loader(user_id):
    return Users.query.filter_by(id=user_id).first()


@login_manager.request_loader
def request_loader(request):
    username = request.form.get('username')
    user = Users.query.filter_by(username=username).first()
    return user if user else None
