"""Server-side thumbnail generation for base64 image data URIs.

Used by The Neoverse to keep list endpoints (archive doors, symbol
constellation, observatory grid) lightweight while the admin UX stays
unchanged — the full-res image is uploaded as before and the thumbnail
is derived automatically on save.
"""
from __future__ import annotations

import base64
import binascii
import io
import logging
import re
from typing import Optional

from PIL import Image

logger = logging.getLogger("neoverse.thumbnails")

# Long-edge target for thumbnails. ~400px renders crisply on retina
# archive doors / symbol glyphs (which top out around 300-320 CSS px)
# while keeping payload < ~60KB per image.
DEFAULT_LONG_EDGE = 400
DEFAULT_JPEG_QUALITY = 78

# Max input size we are willing to decode (safety guard against
# pathological inputs). 15 MB base64 ≈ 11 MB decoded.
MAX_INPUT_BYTES = 15 * 1024 * 1024

_DATA_URI_RE = re.compile(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", re.DOTALL)


def _decode_data_uri(uri: str) -> Optional[tuple[str, bytes]]:
    """Return (mime, raw_bytes) if `uri` is a valid base64 image data URI.
    Returns None for plain URLs or malformed input."""
    if not uri or not isinstance(uri, str):
        return None
    if not uri.startswith("data:image/"):
        return None
    if len(uri) > MAX_INPUT_BYTES:
        return None
    match = _DATA_URI_RE.match(uri)
    if not match:
        return None
    mime = match.group(1).lower()
    try:
        raw = base64.b64decode(match.group(2), validate=False)
    except (ValueError, binascii.Error):
        return None
    return mime, raw


def generate_thumbnail(
    uri: str,
    long_edge: int = DEFAULT_LONG_EDGE,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
) -> Optional[str]:
    """Generate a small base64 JPEG/PNG thumbnail data URI from a full-res
    base64 image data URI.

    - Preserves transparency (PNG) when the source has an alpha channel —
      important for symbol glyphs that must sit on a dark background.
    - Flattens everything else to JPEG against a neutral dark backdrop
      that matches the site theme.
    - Returns None when the input is not a base64 image data URI
      (e.g. an external http(s) URL — we leave those untouched).
    """
    decoded = _decode_data_uri(uri)
    if decoded is None:
        return None
    mime, raw = decoded

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )

            # If alpha channel is declared but fully opaque, flatten to
            # JPEG — PNG with unused alpha is a huge payload waste
            # (seen on album covers exported from design tools).
            if has_alpha:
                try:
                    probe = img.convert("RGBA")
                    alpha_min, _ = probe.getchannel("A").getextrema()
                    if alpha_min >= 255:
                        has_alpha = False
                        img = probe.convert("RGB")
                except Exception:  # pragma: no cover
                    pass

            # Downscale to the target long-edge while preserving aspect ratio.
            img.thumbnail((long_edge, long_edge), Image.LANCZOS)

            buf = io.BytesIO()
            if has_alpha:
                # Preserve transparency — glyphs rendered on dark bg rely on it.
                if img.mode != "RGBA":
                    img = img.convert("RGBA")
                img.save(buf, format="PNG", optimize=True)
                out_mime = "image/png"
            else:
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(
                    buf,
                    format="JPEG",
                    quality=jpeg_quality,
                    optimize=True,
                    progressive=True,
                )
                out_mime = "image/jpeg"

            out_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:{out_mime};base64,{out_b64}"
    except Exception as exc:  # pragma: no cover
        logger.warning("thumbnail generation failed: %s", exc)
        return None


def is_data_uri(value: Optional[str]) -> bool:
    return bool(value) and isinstance(value, str) and value.startswith("data:image/")
