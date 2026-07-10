"""Entrypoint for Railpack FastAPI detection.

Re-exports the FastAPI app from server.py so Railpack's auto-detection
can find it when running uvicorn main:app.
"""
from server import app

__all__ = ["app"]
