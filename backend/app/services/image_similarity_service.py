"""Perceptual image hashing used as supporting duplicate-complaint evidence.

A 64-bit difference hash (dHash) is computed from a grayscale 9x8 thumbnail.
Small Hamming distances indicate the same or a near-identical photograph
(re-uploads, resized or recompressed copies). It is not a semantic image
matcher: two different photographs of the same pothole will usually NOT be
close, so the result is only used as an additional signal inside the normal
category and distance gates.
"""

import io
import logging
from pathlib import Path
from typing import Iterable, Optional

from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)

# Hamming distance (out of 64 bits) at or below which two photos are treated as
# near-identical. Conservative, heuristic value; not calibrated on a labelled set.
NEAR_DUPLICATE_MAX_DISTANCE = 6


class ImageSimilarityService:
    @staticmethod
    def dhash(image_bytes: bytes, hash_size: int = 8) -> Optional[int]:
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                small = img.convert("L").resize((hash_size + 1, hash_size), Image.LANCZOS)
                pixels = list(small.getdata())
        except Exception as exc:  # unreadable image: no evidence, never an error
            logger.debug("dHash unavailable: %s", exc)
            return None
        value = 0
        for row in range(hash_size):
            offset = row * (hash_size + 1)
            for col in range(hash_size):
                value = (value << 1) | int(pixels[offset + col] > pixels[offset + col + 1])
        return value

    @staticmethod
    def hamming(first: int, second: int) -> int:
        return bin(first ^ second).count("1")

    @classmethod
    def local_media_bytes(cls, file_url: str) -> Optional[bytes]:
        """Read a locally stored upload (``/uploads/<name>``); remote media is skipped."""
        if not file_url or not file_url.startswith("/uploads/"):
            return None
        upload_dir = Path(settings.upload_dir).resolve()
        target = (upload_dir / file_url.rsplit("/", 1)[-1]).resolve()
        if not str(target).startswith(str(upload_dir)) or not target.is_file():
            return None
        try:
            return target.read_bytes()
        except OSError:
            return None

    @classmethod
    def min_distance(cls, image_hash: Optional[int], file_urls: Iterable[str]) -> Optional[int]:
        if image_hash is None:
            return None
        best: Optional[int] = None
        for url in file_urls:
            data = cls.local_media_bytes(url)
            if data is None:
                continue
            other = cls.dhash(data)
            if other is None:
                continue
            distance = cls.hamming(image_hash, other)
            best = distance if best is None else min(best, distance)
        return best
