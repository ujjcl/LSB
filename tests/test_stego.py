"""Unit and route tests for LSB Text Steganography v3.0 (PoC)."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from lsb_app import create_app
from lsb_app.config import Config
from lsb_app.crypto import decrypt_text, encrypt_text, generate_fernet_key, validate_fernet_key
from lsb_app.steganography import embed_text_in_image, extract_text_from_image


def _make_test_png_bytes(width: int = 80, height: int = 80) -> bytes:
    rng = np.random.default_rng(42)
    pixels = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(pixels).save(buf, format="PNG")
    return buf.getvalue()


class CryptoTests(unittest.TestCase):
    def test_generate_and_validate_key(self) -> None:
        key = generate_fernet_key()
        self.assertEqual(len(key), 44)
        self.assertEqual(validate_fernet_key(key), key.encode("ascii"))

    def test_accepts_urlsafe_dash_and_underscore_keys(self) -> None:
        # Demo key contains '-' and is a standard valid Fernet key
        self.assertEqual(len(validate_fernet_key(Config.DEMO_KEY)), 44)

    def test_invalid_keys_rejected(self) -> None:
        for bad in ("", "short", "!" * 44, "A" * 43):
            with self.assertRaises(ValueError):
                validate_fernet_key(bad)

    def test_encrypt_decrypt_roundtrip_unicode(self) -> None:
        key = generate_fernet_key()
        sample = "رسالة تجريبية <script>alert(1)</script> 🔐"
        token = encrypt_text(sample, key)
        self.assertEqual(decrypt_text(token, key), sample)


class SteganographyTests(unittest.TestCase):
    def test_embed_and_extract_roundtrip(self) -> None:
        key = generate_fernet_key()
        message = "مرحبا بالعالم — LSB3 round-trip test!"
        png_bytes = _make_test_png_bytes(100, 100)

        with tempfile.TemporaryDirectory() as tmp:
            result = embed_text_in_image(io.BytesIO(png_bytes), message, key, Path(tmp))
            self.assertTrue(result.output_path.is_file())
            self.assertLessEqual(result.mse, 1.0)
            self.assertGreater(result.psnr, 48.0)

            recovered = extract_text_from_image(result.output_path, key)
            self.assertEqual(recovered, message)

    def test_wrong_key_and_plain_image_rejected(self) -> None:
        key1 = generate_fernet_key()
        key2 = generate_fernet_key()
        png_bytes = _make_test_png_bytes(80, 80)

        with tempfile.TemporaryDirectory() as tmp:
            result = embed_text_in_image(io.BytesIO(png_bytes), "secret", key1, Path(tmp))
            with self.assertRaises(ValueError):
                extract_text_from_image(result.output_path, key2)

        with self.assertRaises(ValueError):
            extract_text_from_image(io.BytesIO(png_bytes), key1)

    def test_capacity_limit_enforced(self) -> None:
        key = generate_fernet_key()
        tiny_png = _make_test_png_bytes(10, 10)  # 300 bits = 37 bytes total
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                embed_text_in_image(io.BytesIO(tiny_png), "A" * 500, key, Path(tmp))

    def test_bundled_demo_image_extracts_cleanly(self) -> None:
        demo_path = Config.OUTPUT_FOLDER / Config.DEMO_FILENAME
        self.assertTrue(demo_path.is_file(), "Demo PNG is missing")
        recovered = extract_text_from_image(demo_path, Config.DEMO_KEY)
        self.assertIn("LSB v3.0", recovered)


class FlaskRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.app = create_app(
            {
                "TESTING": True,
                "OUTPUT_FOLDER": Path(self.tmp_dir.name),
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_pages_and_security_headers(self) -> None:
        for path in ("/", "/keys", "/about", "/instructions", "/test"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, path)
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")

        for legacy in ("/key", "/manage_keys"):
            resp = self.client.get(legacy)
            self.assertEqual(resp.status_code, 302)

    def test_api_generate_key(self) -> None:
        resp = self.client.get("/api/generate_key")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(len(validate_fernet_key(data["key"])), 44)

    def test_encrypt_and_decrypt_routes(self) -> None:
        key = generate_fernet_key()
        png_bytes = _make_test_png_bytes(100, 100)
        secret_msg = "اختبار المسارات <b>safe</b>"

        enc_resp = self.client.post(
            "/encrypt",
            data={
                "image": (io.BytesIO(png_bytes), "cover.png"),
                "text": secret_msg,
                "key": key,
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(enc_resp.status_code, 200)

        generated = list(Path(self.tmp_dir.name).glob("encrypted_*.png"))
        self.assertEqual(len(generated), 1)

        with generated[0].open("rb") as fh:
            dec_resp = self.client.post(
                "/decrypt",
                data={
                    "image": (fh, generated[0].name),
                    "key": key,
                },
                content_type="multipart/form-data",
            )
        self.assertEqual(dec_resp.status_code, 200)
        payload = dec_resp.get_json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["decrypted_text"], secret_msg)

    def test_share_and_output_reject_invalid_ids(self) -> None:
        self.assertEqual(self.client.get("/share/not-a-valid-id").status_code, 400)
        self.assertEqual(self.client.get("/output/../../app.py").status_code, 404)
        self.assertEqual(self.client.get("/output/random.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
