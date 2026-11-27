"""HTTP routes and JSON API endpoints for the LSB v3.0 web application."""

from __future__ import annotations

import math
import re
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from .crypto import generate_fernet_key
from .steganography import embed_text_in_image, extract_text_from_image

bp = Blueprint("main", __name__)

_FILE_ID_RE = re.compile(r"^(?:[a-f0-9]{32}|demo)$")
_OUTPUT_FILENAME_RE = re.compile(r"^encrypted_(?:[a-f0-9]{32}|demo)\.png$")


def _allowed_image(filename: str) -> bool:
    ext = Path(filename).suffix.lstrip(".").lower()
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.2f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _read_secret_text() -> str:
    secret_file = request.files.get("secret_file")
    if secret_file and secret_file.filename:
        if Path(secret_file.filename).suffix.lower() != ".txt":
            raise ValueError("يجب أن يكون الملف النصي بامتداد .txt فقط.")
        max_bytes = int(current_app.config["MAX_TEXT_FILE_BYTES"])
        raw = secret_file.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError(
                f"حجم الملف النصي يتجاوز الحد المسموح ({_format_size(max_bytes)})."
            )
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("يجب أن يكون الملف النصي بترميز UTF-8 صالح.") from exc
        if not text.strip():
            raise ValueError("الملف النصي فارغ.")
        return text

    text = request.form.get("text", "")
    if not text.strip():
        raise ValueError("يرجى إدخال النص السري أو رفع ملف نصي (.txt).")
    return text


@bp.route("/")
def index() -> str:
    return render_template("index.html")


@bp.route("/keys")
def keys_page() -> str:
    return render_template("keys.html")


@bp.route("/key")
@bp.route("/manage_keys")
def legacy_keys_redirect() -> Response:
    return redirect(url_for("main.keys_page"), code=302)


@bp.route("/about")
def about() -> str:
    return render_template("about.html")


@bp.route("/instructions")
def instructions() -> str:
    return render_template("instructions.html")


@bp.route("/test")
def test_page() -> str:
    demo_filename = current_app.config["DEMO_FILENAME"]
    return render_template(
        "test.html",
        demo_key=current_app.config["DEMO_KEY"],
        demo_image_url=url_for("main.serve_output", filename=demo_filename),
    )


@bp.route("/api/generate_key", methods=["GET"])
def api_generate_key() -> Response:
    response = jsonify({"success": True, "key": generate_fernet_key()})
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/encrypt", methods=["POST"])
def encrypt_route() -> tuple[str, int] | str:
    try:
        image_file = request.files.get("image")
        if not image_file or not image_file.filename:
            raise ValueError("يرجى اختيار صورة أولًا.")

        if not _allowed_image(image_file.filename):
            allowed = ", ".join(sorted(current_app.config["ALLOWED_IMAGE_EXTENSIONS"])).upper()
            raise ValueError(f"صيغة الصورة غير مدعومة. الصيغ المسموحة: {allowed}")

        text = _read_secret_text()
        user_key = request.form.get("key", "")
        output_dir = Path(current_app.config["OUTPUT_FOLDER"])

        result = embed_text_in_image(image_file.stream, text, user_key, output_dir)

        psnr_display = "∞ dB" if math.isinf(result.psnr) else f"{result.psnr:.2f} dB"
        image_url = url_for("main.serve_output", filename=result.filename)
        share_url = url_for("main.share_page", file_id=result.file_id)

        return render_template(
            "result.html",
            psnr=psnr_display,
            mse=f"{result.mse:.5f}",
            file_id=result.file_id,
            image_url=image_url,
            share_url=share_url,
            file_format="PNG",
            resolution=f"{result.width}x{result.height}",
            file_size=_format_size(result.file_size_bytes),
            payload_size=_format_size(result.payload_bytes),
            capacity_size=_format_size(result.capacity_bytes),
            capacity_used_pct=f"{result.capacity_used_pct:.2f}%",
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
    except ValueError as exc:
        return render_template("error.html", message=str(exc)), 400


@bp.route("/decrypt", methods=["POST"])
def decrypt_route() -> tuple[Response, int] | Response:
    try:
        image_file = request.files.get("image")
        if not image_file or not image_file.filename:
            raise ValueError("يرجى اختيار الصورة المشفّرة أولًا.")

        if not _allowed_image(image_file.filename):
            allowed = ", ".join(sorted(current_app.config["ALLOWED_IMAGE_EXTENSIONS"])).upper()
            raise ValueError(f"صيغة الصورة غير مدعومة. الصيغ المسموحة: {allowed}")

        user_key = request.form.get("key", "")
        extracted_text = extract_text_from_image(image_file.stream, user_key)

        response = jsonify(
            {
                "success": True,
                "decrypted_text": extracted_text,
                "error": None,
            }
        )
        response.headers["Cache-Control"] = "no-store"
        return response
    except ValueError as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "decrypted_text": None,
                    "error": str(exc),
                }
            ),
            400,
        )


@bp.route("/share/<file_id>")
def share_page(file_id: str) -> tuple[str, int] | str:
    if not _FILE_ID_RE.match(file_id):
        return render_template("error.html", message="معرّف الصورة غير صالح."), 400

    filename = f"encrypted_{file_id}.png"
    output_dir = Path(current_app.config["OUTPUT_FOLDER"]).resolve()
    target_path = (output_dir / filename).resolve()

    if target_path.parent != output_dir or not target_path.is_file():
        return (
            render_template(
                "error.html",
                message="الصورة غير موجودة أو انتهت صلاحيتها (تُحذف الصور تلقائيًا بعد 24 ساعة).",
            ),
            404,
        )

    image_url = url_for("main.serve_output", filename=filename, _external=True)
    download_url = url_for("main.serve_output", filename=filename)

    return render_template(
        "share.html",
        image_url=image_url,
        download_url=download_url,
        page_url=request.url,
        is_demo=(file_id == "demo"),
    )


@bp.route("/output/<filename>")
def serve_output(filename: str) -> Response:
    if not _OUTPUT_FILENAME_RE.match(filename):
        abort(404)
    output_dir = Path(current_app.config["OUTPUT_FOLDER"]).resolve()
    return send_from_directory(output_dir, filename, mimetype="image/png")


@bp.route("/manifest.webmanifest")
def manifest() -> Response:
    static_dir = Path(current_app.static_folder or "static").resolve()
    return send_from_directory(
        static_dir,
        "manifest.webmanifest",
        mimetype="application/manifest+json",
    )
