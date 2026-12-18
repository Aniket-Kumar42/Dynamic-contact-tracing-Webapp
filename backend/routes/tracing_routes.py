"""Contact tracing routes (contacts, infection status, alerts, and exposure graph)."""

from flask import Blueprint, current_app, jsonify, request


tracing_bp = Blueprint("tracing", __name__)


@tracing_bp.route("/health", methods=["GET"])
def health():
    result = current_app.tracing_service.health_check()
    status_code = 200 if result.get("status") == "ok" else 503
    return jsonify(result), status_code


@tracing_bp.route("/addContact", methods=["POST"])
def add_contact():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.add_contacts(data))


@tracing_bp.route("/removeContact", methods=["POST"])
def remove_contact():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.remove_contacts(data))


@tracing_bp.route("/markInfected", methods=["POST"])
def mark_infected():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.mark_infected(data))


@tracing_bp.route("/unmarkInfected", methods=["POST"])
def unmark_infected():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.unmark_infected(data))


@tracing_bp.route("/sendInfectionAlert", methods=["POST"])
def send_infection_alert():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.send_infection_alert(data))


@tracing_bp.route("/getMessages", methods=["POST"])
def get_messages():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.get_messages(data))


@tracing_bp.route("/getExposureGraph", methods=["POST"])
def get_exposure_graph():
    data = request.get_json(silent=True) or {}
    return jsonify(current_app.tracing_service.get_exposure_graph(data))
