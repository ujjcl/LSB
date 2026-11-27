"""LSB v3.0 text-in-image steganography codec and image quality metrics.

Binary payload layout (LSB3):
    [4 bytes magic: b"LSB3"]
    [4 bytes ciphertext length: unsigned big-endian uint32]
    [N bytes Fernet ciphertext]

Channel indices are selected without replacement via a deterministic sparse
Fisher-Yates shuffle driven by a SHA-256 counter-mode stream keyed with
HMAC-SHA256(key, b"LSB3-channel-order").
"""

from __future__ import annotations

import hashlib
import hmac
import itertools
import math
import struct
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterator

import numpy as np
from PIL import Image, UnidentifiedImageError

from .crypto import decrypt_text, encrypt_text, validate_fernet_key

MAGIC = b"LSB3"
HEADER_SIZE = 8
CHANNEL_ORDER_CONTEXT = b"LSB3-channel-order"
UINT32_RANGE = 1 << 32
MAX_CHANNELS = 0xFFFFFFFF


@dataclass(frozen=True)
class EmbedResult:
    output_path: Path
    file_id: str
    filename: str
    width: int
    height: int
    file_size_bytes: int
    payload_bytes: int
    capacity_bytes: int
    capacity_used_pct: float
    psnr: float
    mse: float


def max_ciphertext_bytes(width: int, height: int) -> int:
    """Return maximum ciphertext bytes that fit inside an RGB image of size WxH."""
    return max(0, (width * height * 3) // 8 - HEADER_SIZE)


def _channel_index_stream(key_bytes: bytes, total_channels: int) -> Iterator[int]:
    """Yield unique RGB channel indices in a deterministic key-seeded order."""
    if total_channels <= 0 or total_channels > MAX_CHANNELS:
        raise ValueError("أبعاد الصورة غير مدعومة.")

    seed = hmac.new(key_bytes, CHANNEL_ORDER_CONTEXT, hashlib.sha256).digest()
    counter = 0
    words: tuple[int, ...] = ()
    word_idx = 8

    def next_u32() -> int:
        nonlocal counter, words, word_idx
        if word_idx >= 8:
            digest = hashlib.sha256(seed + counter.to_bytes(8, "big")).digest()
            counter += 1
            words = struct.unpack(">8I", digest)
            word_idx = 0
        value = words[word_idx]
        word_idx += 1
        return value

    swaps: dict[int, int] = {}
    for i in range(total_channels):
        span = total_channels - i
        limit = UINT32_RANGE - (UINT32_RANGE % span)
        while True:
            r = next_u32()
            if r < limit:
                j = i + (r % span)
                break

        val_i = swaps.pop(i, i)
        if j == i:
            yield val_i
        else:
            val_j = swaps.get(j, j)
            swaps[j] = val_i
            yield val_j


def calculate_psnr_mse(original: np.ndarray, stego: np.ndarray) -> tuple[float, float]:
    """Calculate PSNR (dB) and MSE between two RGB uint8 arrays using float64."""
    diff = original.astype(np.float64) - stego.astype(np.float64)
    mse = float(np.mean(diff * diff))
    if mse == 0.0:
        return float("inf"), 0.0
    psnr = 20.0 * math.log10(255.0 / math.sqrt(mse))
    return psnr, mse


def _load_rgb_array(image_source: str | Path | BinaryIO) -> np.ndarray:
    """Open an image source and convert it into a contiguous RGB uint8 array."""
    try:
        with Image.open(image_source) as img:
            rgb_img = img.convert("RGB")
            return np.array(rgb_img, dtype=np.uint8)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValueError("الملف المرفوع ليس صورة صالحة أو أنه تالف أو أبعاده ضخمة جدًا.") from exc


def embed_text_in_image(
    image_source: str | Path | BinaryIO,
    text: str,
    raw_key: str | bytes,
    output_dir: Path,
) -> EmbedResult:
    """Encrypt text with Fernet, embed it in an image using LSB3, and save as PNG."""
    key_bytes = validate_fernet_key(raw_key)
    ciphertext = encrypt_text(text, key_bytes)

    header = MAGIC + struct.pack(">I", len(ciphertext))
    payload = header + ciphertext
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))
    total_bits = int(bits.size)

    original = _load_rgb_array(image_source)
    height, width = int(original.shape[0]), int(original.shape[1])
    total_channels = int(original.size)
    capacity_bytes = total_channels // 8

    if total_bits > total_channels:
        max_ct = max(0, capacity_bytes - HEADER_SIZE)
        raise ValueError(
            f"حجم النص المشفّر ({len(ciphertext):,} بايت) يتجاوز سعة هذه الصورة "
            f"({max_ct:,} بايت كحد أقصى). استخدم صورة أكبر أو نصًا أقصر."
        )

    stream = _channel_index_stream(key_bytes, total_channels)
    indices = np.fromiter(
        itertools.islice(stream, total_bits),
        dtype=np.int64,
        count=total_bits,
    )

    stego = original.copy()
    flat = stego.reshape(-1)
    flat[indices] = (flat[indices] & np.uint8(0xFE)) | bits

    psnr, mse = calculate_psnr_mse(original, stego)

    output_dir.mkdir(parents=True, exist_ok=True)
    file_id = uuid.uuid4().hex
    filename = f"encrypted_{file_id}.png"
    output_path = output_dir / filename
    Image.fromarray(stego).save(output_path, format="PNG", optimize=True)

    capacity_used_pct = (len(payload) / capacity_bytes * 100.0) if capacity_bytes else 0.0

    return EmbedResult(
        output_path=output_path,
        file_id=file_id,
        filename=filename,
        width=width,
        height=height,
        file_size_bytes=output_path.stat().st_size,
        payload_bytes=len(payload),
        capacity_bytes=capacity_bytes,
        capacity_used_pct=capacity_used_pct,
        psnr=psnr,
        mse=mse,
    )


def extract_text_from_image(
    image_source: str | Path | BinaryIO,
    raw_key: str | bytes,
) -> str:
    """Extract and decrypt a hidden LSB3 message from a lossless stego image."""
    key_bytes = validate_fernet_key(raw_key)
    flat = _load_rgb_array(image_source).reshape(-1)
    total_channels = int(flat.size)

    if total_channels < HEADER_SIZE * 8:
        raise ValueError("الصورة صغيرة جدًا ولا يمكن أن تحتوي على بيانات مخفية.")

    stream = _channel_index_stream(key_bytes, total_channels)
    header_bits_count = HEADER_SIZE * 8
    header_idx = np.fromiter(
        itertools.islice(stream, header_bits_count),
        dtype=np.int64,
        count=header_bits_count,
    )
    header = np.packbits(flat[header_idx] & np.uint8(1)).tobytes()

    if header[:4] != MAGIC:
        raise ValueError(
            "فشل الاستخراج: المفتاح غير صحيح، أو الصورة تم ضغطها/تعديلها، "
            "أو لا تحتوي على رسالة مشفّرة بهذا الإصدار (v3.0)."
        )

    ciphertext_len = struct.unpack(">I", header[4:8])[0]
    if ciphertext_len == 0 or (HEADER_SIZE + ciphertext_len) * 8 > total_channels:
        raise ValueError("بيانات الترويسة غير صالحة أو الصورة تالفة.")

    body_bits_count = ciphertext_len * 8
    body_idx = np.fromiter(
        itertools.islice(stream, body_bits_count),
        dtype=np.int64,
        count=body_bits_count,
    )
    ciphertext = np.packbits(flat[body_idx] & np.uint8(1)).tobytes()
    return decrypt_text(ciphertext, key_bytes)
