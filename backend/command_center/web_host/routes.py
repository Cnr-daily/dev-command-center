from pathlib import Path
from flask import Flask, abort, send_from_directory


_ALLOWED_FRONTEND_SUFFIXES = {".html", ".css", ".js", ".mjs", ".svg", ".png", ".jpg", ".webp", ".ico"}


def register_web_routes(app: Flask, frontend_root: Path) -> None:
    @app.get("/")
    def frontend_home():
        return send_from_directory(frontend_root, "index.html")

    @app.get("/<path:filename>")
    def frontend_file(filename: str):
        if Path(filename).suffix.lower() not in _ALLOWED_FRONTEND_SUFFIXES:
            abort(404)
        return send_from_directory(frontend_root, filename)
