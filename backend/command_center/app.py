from pathlib import Path

from flask import Flask, redirect, request

from .api_engine.dispatcher import ApiDispatcher
from .api_engine.http import create_api_blueprint
from .modules.cloudflare_workers.oauth import OAuthError, start_login
from .modules.registry import build_route_registry
from .web_host.routes import register_web_routes


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ROOT = PROJECT_ROOT / "frontend"


def create_app(squid_inspector=None) -> Flask:
    if not (FRONTEND_ROOT / "index.html").is_file():
        raise RuntimeError("Frontend index.html was not found.")
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=1024 * 1024,
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    dispatcher = ApiDispatcher(build_route_registry(squid_inspector=squid_inspector))
    app.extensions["api_dispatcher"] = dispatcher
    app.register_blueprint(create_api_blueprint(dispatcher))
    register_web_routes(app, FRONTEND_ROOT)

    @app.get("/oauth/cloudflare/start")
    def cloudflare_oauth_start():
        try:
            target = start_login(request.host_url + "workers.html")
        except OAuthError as error:
            return {"status": "error", "error": {"code": error.code, "message": error.message}}, error.status_code
        return redirect(target)

    @app.errorhandler(413)
    def request_too_large(_error):
        return {
            "status": "error",
            "error": {"code": "request_too_large", "message": "Request body is too large."},
        }, 413

    return app
