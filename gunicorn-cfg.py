# -*- encoding: utf-8 -*-
"""Gunicorn configuration for production deployment."""

bind = '0.0.0.0:5000'
workers = 2
accesslog = '-'
loglevel = 'info'
capture_output = True
enable_stdio_inheritance = True
timeout = 120
