from fastapi import FastAPI

from bhaashekali.bootstrap import Services


def mount_ui(app: FastAPI, services: Services) -> FastAPI:
    return app
