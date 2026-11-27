"""Flask application factory for the LSB v3.0 PoC web app."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from .cleanup import start_cleanup_worker
from .config import BASE_DIR, Config
from .routes import bp


def _wants_json() -> bool:
    return request.path.startswith("/api/") or request.path == "/decrypt"


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    Path(app.config["OUTPUT_FOLDER"]).mkdir(parents=True, exist_ok=True)
    app.register_blueprint(bp)

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        return {
            "app_version": app.config["APP_VERSION"],
            "repo_url": app.config["REPO_URL"],
            "ttl_hours": app.config["FILE_TTL_HOURS"],
        }

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    @app.errorhandler(404)
    def handle_not_found(_error: Any) -> tuple[Response | str, int]:
        if _wants_json():
            return jsonify({"success": False, "error": "المسار غير موجود."}), 404
        return render_template("error.html", message="الصفحة المطلوبة غير موجودة."), 404

    @app.errorhandler(413)
    def handle_too_large(_error: Any) -> tuple[Response | str, int]:
        max_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        msg = f"حجم الملف المرفوع يتجاوز الحد الأقصى المسموح ({max_mb} MB)."
        if _wants_json():
            return jsonify({"success": False, "error": msg}), 413
        return render_template("error.html", message=msg), 413

    @app.errorhandler(500)
    def handle_server_error(_error: Any) -> tuple[Response | str, int]:
        msg = "حدث خطأ داخلي غير متوقع أثناء المعالجة."
        if _wants_json():
            return jsonify({"success": False, "error": msg}), 500
        return render_template("error.html", message=msg), 500

    start_cleanup_worker(app)
    return app
