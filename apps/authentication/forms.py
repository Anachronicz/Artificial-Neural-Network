# -*- encoding: utf-8 -*-
"""
Authentication – WTForms
========================
Login and registration form definitions with built-in validation.
"""

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField
from wtforms.validators import Email, DataRequired


class LoginForm(FlaskForm):
    """Sign-in form."""
    username = StringField(
        'Username', id='username_login', validators=[DataRequired()]
    )
    password = PasswordField(
        'Password', id='pwd_login', validators=[DataRequired()]
    )


class CreateAccountForm(FlaskForm):
    """Registration form."""
    username = StringField(
        'Username', id='username_create', validators=[DataRequired()]
    )
    email = StringField(
        'Email', id='email_create', validators=[DataRequired(), Email()]
    )
    password = PasswordField(
        'Password', id='pwd_create', validators=[DataRequired()]
    )
