"""ASGI entry point: uvicorn snag.api.main:app"""

from snag.api.app import create_app

app = create_app()
