"""Flask application factory and server entry point."""

import sys
from pathlib import Path
from typing import Optional

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Config
from backend.database.connection import DatabaseManager, MySQLError
from backend.database.repository import ContactTracingRepository
from backend.routes.auth_routes import auth_bp
from backend.routes.tracing_routes import tracing_bp
from backend.services.cpp_engine import CppGraphEngine
from backend.services.tracing_service import TracingService


def create_app(
    config: Optional[Config] = None,
    repository: Optional[ContactTracingRepository] = None,
    cpp_engine: Optional[CppGraphEngine] = None,
    init_db_on_start: bool = True,
) -> Flask:
    """Create and configure the Flask application instance."""
    cfg = config or Config()
    frontend_dir = PROJECT_ROOT / "frontend"

    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")
    CORS(app, resources={r"/*": {"origins": cfg.CORS_ORIGINS}})

    if repository is None:
        db_manager = DatabaseManager(cfg)
        if init_db_on_start:
            try:
                db_manager.ensure_schema()
            except MySQLError as exc:
                print(f"[WARN] Could not initialize MySQL schema on startup: {exc}")
        repository = ContactTracingRepository(db_manager)

    if cpp_engine is None:
        cpp_engine = CppGraphEngine(build_on_missing=cfg.CPP_BUILD_ON_MISSING)

    app.tracing_service = TracingService(
        repository=repository,
        cpp_engine=cpp_engine,
        max_depth=cfg.EXPOSURE_MAX_DEPTH,
    )

    app.register_blueprint(auth_bp)
    app.register_blueprint(tracing_bp)

    @app.route("/", methods=["GET"])
    def serve_index():
        return send_from_directory(frontend_dir, "index.html")

    @app.errorhandler(MySQLError)
    def handle_mysql_error(exc: MySQLError):
        return jsonify({"status": "error", "msg": f"Database error: {exc}"}), 503

    return app


if __name__ == "__main__":
    cfg = Config()
    application = create_app(config=cfg)
    application.run(debug=cfg.FLASK_DEBUG, port=cfg.FLASK_PORT, host=cfg.FLASK_HOST)
