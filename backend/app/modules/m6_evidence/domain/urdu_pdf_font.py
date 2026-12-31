# m6_evidence — Urdu Nastaliq shaping for PDF exports (P06-036).
"""Embed a free system Nastaliq font with real OpenType shaping.

One job: when this machine carries a free Urdu font (Noto Nastaliq
Urdu, SIL OFL 1.1) and the system HarfBuzz library, shape Urdu text
into positioned glyphs the stdlib PDF writer can embed. When either
is absent the caller keeps the honest fallback (English titles plus
a printed limit note) instead of printing garbled glyphs — a slim
production image without the font/library therefore degrades
visibly, never silently. No font is vendored into Git and no new
Python dependency is added: shaping is the system library through
ctypes, used only for this export path.

Glyph positions come from HarfBuzz (advances and x/y offsets in
1000-unit em space); the caller places each glyph explicitly, which
is what Nastaliq's stacked forms require. ToUnicode mapping is by
cluster back to the original characters, so copied/extracted text
is the real Urdu string.
"""

from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass
from pathlib import Path

# Free system font locations (OFL Noto Nastaliq Urdu). An operator
# may point SIFTLY_URDU_FONT_PATH at another free Nastaliq TTF.
_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoNastaliqUrdu-Regular.ttf",
    "/usr/share/fonts/noto/NotoNastaliqUrdu-Regular.ttf",
    "/usr/local/share/fonts/NotoNastaliqUrdu-Regular.ttf",
)
_HARFBUZZ_CANDIDATES = ("libharfbuzz.so.0", "libharfbuzz.so")
_HB_DIRECTION_RTL = 5
_HB_SCRIPT_ARAB = 0x41726162  # 'Arab'


@dataclass(frozen=True)
class ShapedGlyph:
    """One shaped glyph: id, advance and offsets (1000-unit em)."""

    glyph_id: int
    x_advance: int
    x_offset: int
    y_offset: int
    cluster_text: str


@dataclass(frozen=True)
class UrduFont:
    """An embeddable Urdu font plus its shaping entry point."""

    font_bytes: bytes
    font_name: str
    licence_note: str

    def shape(self, text: str) -> list[ShapedGlyph] | None:
        """Shape one Urdu line right-to-left; None when unavailable."""
        return _shape_with_harfbuzz(self.font_bytes, text)


def find_urdu_font() -> UrduFont | None:
    """Return the free system Nastaliq font when present and usable."""
    env_path = os.environ.get("SIFTLY_URDU_FONT_PATH", "").strip()
    candidates = (env_path, *_FONT_CANDIDATES) if env_path else _FONT_CANDIDATES
    for candidate in candidates:
        path = Path(candidate)
        try:
            data = path.read_bytes()
        except OSError:
            continue
        # TrueType magic only; a renamed non-font must not embed.
        if len(data) < 1024 or data[:4] not in (b"\x00\x01\x00\x00", b"true"):
            continue
        if _load_harfbuzz() is None:
            return None
        return UrduFont(
            font_bytes=data,
            font_name="NotoNastaliqUrdu",
            licence_note="Noto Nastaliq Urdu (SIL Open Font License 1.1), system font",
        )
    return None


class _GlyphInfo(ctypes.Structure):
    _fields_ = [
        ("codepoint", ctypes.c_uint32),
        ("mask", ctypes.c_uint32),
        ("cluster", ctypes.c_uint32),
        ("var1", ctypes.c_uint32),
        ("var2", ctypes.c_uint32),
    ]


class _GlyphPos(ctypes.Structure):
    _fields_ = [
        ("x_advance", ctypes.c_int32),
        ("y_advance", ctypes.c_int32),
        ("x_offset", ctypes.c_int32),
        ("y_offset", ctypes.c_int32),
        ("var", ctypes.c_uint32),
    ]


def _load_harfbuzz() -> ctypes.CDLL | None:
    for name in _HARFBUZZ_CANDIDATES:
        try:
            return ctypes.CDLL(name)
        except OSError:
            continue
    return None


def _shape_with_harfbuzz(font_bytes: bytes, text: str) -> list[ShapedGlyph] | None:
    """Shape via system HarfBuzz; any failure returns None (fallback)."""
    hb = _load_harfbuzz()
    if hb is None or not text.strip():
        return None
    try:
        hb.hb_blob_create.restype = ctypes.c_void_p
        hb.hb_face_create.restype = ctypes.c_void_p
        hb.hb_font_create.restype = ctypes.c_void_p
        hb.hb_buffer_create.restype = ctypes.c_void_p
        hb.hb_buffer_get_glyph_infos.restype = ctypes.POINTER(_GlyphInfo)
        hb.hb_buffer_get_glyph_positions.restype = ctypes.POINTER(_GlyphPos)
        # HB_MEMORY_MODE_DUPLICATE = 0: HarfBuzz copies the font bytes.
        blob = hb.hb_blob_create(font_bytes, len(font_bytes), 0, None, None)
        face = hb.hb_face_create(blob, 0)
        font = hb.hb_font_create(face)
        if not blob or not face or not font:
            return None
        hb.hb_font_set_scale(font, 1000, 1000)
        buffer = hb.hb_buffer_create()
        encoded = text.encode("utf-8")
        hb.hb_buffer_add_utf8(buffer, encoded, len(encoded), 0, -1)
        hb.hb_buffer_set_direction(buffer, _HB_DIRECTION_RTL)
        hb.hb_buffer_set_script(buffer, _HB_SCRIPT_ARAB)
        hb.hb_buffer_set_language(buffer, hb.hb_language_from_string(b"ur", 2))
        hb.hb_shape(font, buffer, None, 0)
        count = ctypes.c_uint(0)
        infos = hb.hb_buffer_get_glyph_infos(buffer, ctypes.byref(count))
        positions = hb.hb_buffer_get_glyph_positions(buffer, ctypes.byref(count))
        glyphs: list[ShapedGlyph] = []
        for index in range(count.value):
            info = infos[index]
            pos = positions[index]
            # Cluster is a byte offset into the UTF-8 input; map back
            # to the character(s) it came from for ToUnicode.
            start = info.cluster
            cluster_text = encoded[start : start + 4].decode("utf-8", "ignore")[:1]
            glyphs.append(
                ShapedGlyph(
                    glyph_id=int(info.codepoint),
                    x_advance=int(pos.x_advance),
                    x_offset=int(pos.x_offset),
                    y_offset=int(pos.y_offset),
                    cluster_text=cluster_text or " ",
                )
            )
        hb.hb_buffer_destroy(buffer)
        hb.hb_font_destroy(font)
        hb.hb_face_destroy(face)
        hb.hb_blob_destroy(blob)
        return glyphs or None
    except Exception:  # shaping must never break the export
        return None
