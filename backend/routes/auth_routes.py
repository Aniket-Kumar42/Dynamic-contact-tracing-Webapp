"""Authentication routes (/register, /login)."""

from flask import Blueprint, current_app, jsonify, request


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    result = current_app.tracing_service.register_user(data)
    return jsonify(result)


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    result = current_app.tracing_service.login_user(data)
    return jsonify(result)
