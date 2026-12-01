"""WSGI entry point for Gunicorn / PythonAnywhere / Waitress."""

from app import create_app

app = create_app()
application = app

