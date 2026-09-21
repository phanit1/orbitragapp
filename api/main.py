"""Vercel serverless entrypoint.

This file exposes the ASGI `app` object imported from the backend FastAPI
application so Vercel's Python builder can invoke it.
"""
from backend.app.main import app

# Vercel (and many ASGI hosts) will look for a top-level `app` variable.
