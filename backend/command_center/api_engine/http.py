from flask import Blueprint, jsonify, request

from .dispatcher import ApiDispatcher
from .errors import ApiDispatchError
from .packet import ApiPacket


def create_api_blueprint(dispatcher: ApiDispatcher) -> Blueprint:
    api = Blueprint("api", __name__, url_prefix="/api")

    @api.get("/health")
    def health():
        return jsonify({"status": "ready", "route_count": dispatcher.route_count})

    @api.post("/dispatch")
    def dispatch():
        if not request.is_json:
            return _error(ApiDispatchError("json_required", "Send a JSON packet.", 400))
        try:
            packet = ApiPacket.parse(request.get_json(silent=True))
            return jsonify(dispatcher.dispatch(packet))
        except ApiDispatchError as error:
            return _error(error)

    return api


def _error(error: ApiDispatchError):
    return jsonify({"status": "error", "error": error.as_dict()}), error.status_code
