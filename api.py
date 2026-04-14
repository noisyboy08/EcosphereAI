"""
Compatibility entrypoint.

Prefer running: uvicorn main:app --reload
This file keeps older commands (uvicorn api:app) working.
"""

from main import app