from dataclasses import replace

from PIL import Image, ImageDraw, ImageFont

from backend.app.config import settings
from backend.app.rendering import clipper
from backend.app.rendering.captions import (
    _hex_to_ass_bgr,
    _highlight_keywords,
    _split_caption_chunks,
    _wrap_caption,
    build_caption_events,
    write_ass_captions,
)
from backend.app.models import TranscriptSegment


# --- canvas filter -------------------------------------------------------------


def test_canvas_filter_uses_blur_when_available(monkeypatch):
    monkeypatch.setattr(clipper, "_probe_dimensions", lambda *a, **k: (1920, 1080))
    monkeypatch.setattr(clipper, "_ffmpeg_has_filter", lambda *a, **k: True)
    flt = clipper._build_canvas_filter(clipper.Path("x.mp4"), replace(settings, render_layout="blur_fill"))
    assert "split=2" in flt and "gblur=sigma=24" in flt
    assert flt.endswith("[v]")


def test_canvas_filter_falls_back_to_solid_without_blur(monkeypatch):
    monkeypatch.setattr(clipper, "_probe_dimensions", lambda *a, **k: (1920, 1080))
    monkeypatch.setattr(clipper, "_ffmpeg_has_filter", lambda *a, **k: False)
    flt = clipper._build_canvas_filter(clipper.Path("x.mp4"), replace(settings, render_layout="blur_fill"))
    assert "pad=" in flt and "split" not in flt
    assert flt.endswith("[v]")


def test_canvas_filter_crops_vertical_source(monkeypatch):
    monkeypatch.setattr(clipper, "_probe_dimensions", lambda *a, **k: (1080, 1920))
    monkeypatch.setattr(clipper, "_ffmpeg_has_filter", lambda *a, **k: True)
    flt = clipper._build_canvas_filter(clipper.Path("x.mp4"), replace(settings, render_layout="blur_fill"))
    assert "crop=1080:1920" in flt and "split" not in flt


# --- caption styling -----------------------------------------------------------


def test_hex_to_ass_bgr_orders_channels():
    assert _hex_to_ass_bgr("#D7F05F") == "&H5FF0D7&"
    assert _hex_to_ass_bgr("bad") == "&H5FF0D7&"


def test_highlight_keywords_wraps_only_keywords():
    out = _highlight_keywords(r"Bà đuổi khỏi nhà ngay", "&H5FF0D7&")
    assert "{\\1c&H5FF0D7&}đuổi khỏi nhà{\\1c&H00FFFFFF&}" in out
    assert _highlight_keywords("Hai người trò chuyện", "&H5FF0D7&") == "Hai người trò chuyện"


def test_caption_chunks_are_short():
    text = " ".join(["chuyện"] * 40)
    chunks = _split_caption_chunks(text)
    assert chunks and all(len(c) <= 34 for c in chunks)
    assert _wrap_caption(text).count(r"\N") <= 1  # at most 2 lines


def test_ass_style_carries_fontsize_and_bottom_alignment(tmp_path):
    transcript = [TranscriptSegment(0.0, 4.0, "Bà đuổi khỏi nhà ngay lập tức")]
    out = write_ass_captions(transcript, 0.0, 4.0, tmp_path / "c.ass", replace(settings, render_caption_fontsize=84))
    body = out.read_text(encoding="utf-8")
    assert "Style: Default,Arial,84," in body
    assert ",2,80,80,300,1" in body  # alignment 2 (bottom-center) + margins
    assert "[Events]" in body and "Dialogue:" in body
    assert "&H5FF0D7&" in body  # keyword accent applied


def test_build_caption_events_within_clip_window():
    transcript = [
        TranscriptSegment(0.0, 2.0, "Trước clip"),
        TranscriptSegment(10.0, 14.0, "Trong clip căng thẳng"),
        TranscriptSegment(100.0, 102.0, "Sau clip"),
    ]
    events = build_caption_events(transcript, 8.0, 20.0)
    assert events
    assert all(0 <= start < end for start, end, _ in events)


# --- PIL overlay writers -------------------------------------------------------


def _has_visible_pixels(path) -> bool:
    with Image.open(path) as img:
        assert img.size == (1080, 1920)
        alpha = img.convert("RGBA").getchannel("A")
        return alpha.getextrema()[1] > 0


def test_title_png_renders_without_brand(tmp_path):
    out = tmp_path / "title.png"
    clipper._write_title_png(
        png_path=out,
        title="Bị đuổi khỏi nhà ngay trước mặt mọi người",
        font_name=settings.caption_font,
        accent_color=settings.render_accent_color,
        brand_name=None,
        logo_path=None,
        image_cls=Image,
        draw_cls=ImageDraw,
        font_cls=ImageFont,
    )
    assert out.exists() and _has_visible_pixels(out)


def test_caption_png_renders(tmp_path):
    out = tmp_path / "cap.png"
    clipper._write_caption_png(
        png_path=out,
        text=r"Cũng nói nữa\Ncâu chuyện căng",
        font_name=settings.caption_font,
        image_cls=Image,
        draw_cls=ImageDraw,
        font_cls=ImageFont,
    )
    assert out.exists() and _has_visible_pixels(out)
