from __future__ import annotations

import shutil
import subprocess
import textwrap
from pathlib import Path

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.models import Highlight, TranscriptSegment
from app.shorts_pipeline.rendering.captions import build_caption_events, write_ass_captions
from app.shorts_pipeline.utils import ensure_dir, run_command, slugify


CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920
# Legacy "bars" layout: where the centered video sits on the solid canvas.
VIDEO_TOP = 520
VIDEO_MAX_HEIGHT = 760
# Title scrim covers the top of the frame for headline legibility over the blur.
TITLE_SCRIM_HEIGHT = 430


def render_highlights(
    source_video: Path,
    transcript: list[TranscriptSegment],
    highlights: list[Highlight],
    output_dir: Path,
    cfg: Settings = settings,
    add_captions: bool = True,
) -> list[Path]:
    ensure_dir(output_dir)
    rendered: list[Path] = []
    for index, highlight in enumerate(highlights, start=1):
        rendered.append(
            render_single_highlight(
                source_video=source_video,
                transcript=transcript,
                highlight=highlight,
                output_dir=output_dir,
                index=index,
                cfg=cfg,
                add_captions=add_captions,
            )
        )
    return rendered


def render_single_highlight(
    source_video: Path,
    transcript: list[TranscriptSegment],
    highlight: Highlight,
    output_dir: Path,
    index: int,
    cfg: Settings = settings,
    add_captions: bool = True,
) -> Path:
    duration = highlight.end - highlight.start
    name = f"{index:02d}-{slugify(highlight.title, fallback='clip')}"
    vertical_clip = output_dir / f"{name}.vertical.mp4"
    titled_clip = output_dir / f"{name}.titled.mp4"
    final_clip = output_dir / f"{name}.mp4"

    # Cut + 9:16 compose in one re-encode pass. Seeking on this re-encode (not a
    # prior ``-c copy`` pass) gives a frame-accurate start, so burned captions —
    # timed from ``highlight.start`` — stay in sync with the picture.
    canvas_filter = _build_canvas_filter(source_video, cfg)
    run_command(
        [
            cfg.ffmpeg_bin,
            "-y",
            "-ss",
            str(highlight.start),
            "-i",
            str(source_video),
            "-t",
            str(duration),
            "-filter_complex",
            canvas_filter,
            "-map",
            "[v]",
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            str(vertical_clip),
        ]
    )

    caption_input = vertical_clip
    if _render_title_overlay(
        input_clip=vertical_clip,
        title=highlight.title,
        output_dir=output_dir,
        name=name,
        output_clip=titled_clip,
        cfg=cfg,
    ):
        caption_input = titled_clip

    if add_captions:
        ass_path = output_dir / f"{name}.ass"
        write_ass_captions(transcript, highlight.start, highlight.end, ass_path, cfg)
        if _ffmpeg_has_filter(cfg.ffmpeg_bin, "subtitles"):
            escaped_ass = _ffmpeg_filter_path(ass_path)
            run_command(
                [
                    cfg.ffmpeg_bin,
                    "-y",
                    "-i",
                    str(caption_input),
                    "-vf",
                    f"subtitles=filename='{escaped_ass}'",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "fast",
                    "-crf",
                    "18",
                    "-c:a",
                    "copy",
                    str(final_clip),
                ]
            )
        elif _render_png_overlay_captions(
            vertical_clip=caption_input,
            transcript=transcript,
            highlight=highlight,
            output_dir=output_dir,
            name=name,
            final_clip=final_clip,
            cfg=cfg,
        ):
            pass
        else:
            print(
                "Captions requested, but this ffmpeg build has no subtitles/libass filter "
                "and PNG overlay fallback is unavailable. Rendering clip without burned captions. "
                "Install ffmpeg-full or set FFMPEG_BIN to a build with libass for ASS captions."
            )
            caption_input.replace(final_clip)
    else:
        caption_input.replace(final_clip)

    for temp in [vertical_clip, titled_clip]:
        if temp.exists():
            temp.unlink()

    return final_clip


def _ffmpeg_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _ffmpeg_has_filter(ffmpeg_bin: str, filter_name: str) -> bool:
    try:
        result = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return any(line.split()[1:2] == [filter_name] for line in result.stdout.splitlines())


def _probe_dimensions(video_path: Path, cfg: Settings) -> tuple[int, int] | None:
    """Read source width/height with ffprobe; None if it can't be determined."""
    try:
        result = subprocess.run(
            [
                cfg.ffprobe_bin,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "csv=p=0:s=x",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    parts = result.stdout.strip().split("x")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return int(parts[0]), int(parts[1])
    return None


def _build_canvas_filter(video_path: Path, cfg: Settings) -> str:
    """Build the 9:16 compose filtergraph, labelled output ``[v]``.

    Default ``blur_fill`` fills the frame with a blurred copy of the video behind
    the sharp, full-width centered video — no flat dead bars. Falls back through
    boxblur and finally the legacy solid-color pad so libass-less / blur-less
    builds still render.
    """
    layout = cfg.render_layout
    dims = _probe_dimensions(video_path, cfg)
    is_vertical = bool(dims and dims[1] and dims[0] / dims[1] <= 0.66)

    if layout == "bars":
        return _solid_pad_filter(cfg)
    if layout == "crop" or is_vertical:
        return (
            f"[0:v]scale={CANVAS_WIDTH}:{CANVAS_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={CANVAS_WIDTH}:{CANVAS_HEIGHT},setsar=1[v]"
        )

    blur = None
    if _ffmpeg_has_filter(cfg.ffmpeg_bin, "gblur"):
        blur = f"gblur=sigma={max(1, cfg.render_blur_sigma)}"
    elif _ffmpeg_has_filter(cfg.ffmpeg_bin, "boxblur"):
        blur = "boxblur=20:2"
    if not blur:
        return _solid_pad_filter(cfg)

    return (
        "[0:v]split=2[bg][fg];"
        f"[bg]scale={CANVAS_WIDTH}:{CANVAS_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={CANVAS_WIDTH}:{CANVAS_HEIGHT},{blur}[bg2];"
        f"[fg]scale={CANVAS_WIDTH}:-2[fg2];"
        "[bg2][fg2]overlay=(W-w)/2:(H-h)/2,setsar=1[v]"
    )


def _solid_pad_filter(cfg: Settings) -> str:
    bar_color = _ffmpeg_color(cfg.render_bar_color)
    return (
        f"[0:v]scale={CANVAS_WIDTH}:{VIDEO_MAX_HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={CANVAS_WIDTH}:{CANVAS_HEIGHT}:(ow-iw)/2:{VIDEO_TOP}:color={bar_color},"
        "setsar=1[v]"
    )


def _render_title_overlay(
    input_clip: Path,
    title: str,
    output_dir: Path,
    name: str,
    output_clip: Path,
    cfg: Settings,
) -> bool:
    if not _ffmpeg_has_filter(cfg.ffmpeg_bin, "overlay"):
        return False

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False

    overlay_path = output_dir / f"{name}.title.png"
    try:
        _write_title_png(
            png_path=overlay_path,
            title=title,
            font_name=cfg.caption_font,
            accent_color=cfg.render_accent_color,
            brand_name=cfg.brand_name if cfg.render_show_brand else None,
            logo_path=cfg.brand_logo_path if cfg.render_show_brand else None,
            image_cls=Image,
            draw_cls=ImageDraw,
            font_cls=ImageFont,
        )
        run_command(
            [
                cfg.ffmpeg_bin,
                "-y",
                "-i",
                str(input_clip),
                "-i",
                str(overlay_path),
                "-filter_complex",
                "[0:v][1:v]overlay=0:0[v]",
                "-map",
                "[v]",
                "-map",
                "0:a?",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-c:a",
                "copy",
                str(output_clip),
            ]
        )
        return True
    except Exception as exc:
        print(f"Title overlay failed, rendering without title: {exc}")
        return False
    finally:
        if overlay_path.exists():
            overlay_path.unlink()


def _render_png_overlay_captions(
    vertical_clip: Path,
    transcript: list[TranscriptSegment],
    highlight: Highlight,
    output_dir: Path,
    name: str,
    final_clip: Path,
    cfg: Settings,
) -> bool:
    if not _ffmpeg_has_filter(cfg.ffmpeg_bin, "overlay"):
        return False

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False

    events = build_caption_events(transcript, highlight.start, highlight.end)
    if not events:
        vertical_clip.replace(final_clip)
        return True

    caption_dir = ensure_dir(output_dir / f"{name}.caption_png")
    png_paths: list[Path] = []
    try:
        for index, (_start, _end, text) in enumerate(events, start=1):
            png_path = caption_dir / f"{index:04d}.png"
            _write_caption_png(
                png_path=png_path,
                text=text,
                font_name=cfg.caption_font,
                image_cls=Image,
                draw_cls=ImageDraw,
                font_cls=ImageFont,
            )
            png_paths.append(png_path)

        cmd = [cfg.ffmpeg_bin, "-y", "-i", str(vertical_clip)]
        for png_path in png_paths:
            cmd.extend(["-i", str(png_path)])

        filters: list[str] = []
        current_label = "0:v"
        for index, (start, end, _text) in enumerate(events, start=1):
            next_label = f"v{index}"
            filters.append(
                f"[{current_label}][{index}:v]overlay=0:0:"
                f"enable='gte(t,{start:.3f})*lt(t,{end:.3f})'[{next_label}]"
            )
            current_label = next_label

        cmd.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                f"[{current_label}]",
                "-map",
                "0:a?",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-c:a",
                "copy",
                "-shortest",
                str(final_clip),
            ]
        )
        run_command(cmd)
        return True
    except Exception as exc:
        print(f"PNG caption overlay failed, rendering without captions: {exc}")
        return False
    finally:
        shutil.rmtree(caption_dir, ignore_errors=True)


def _write_caption_png(
    png_path: Path,
    text: str,
    font_name: str,
    image_cls: object,
    draw_cls: object,
    font_cls: object,
) -> None:
    width = CANVAS_WIDTH
    height = CANVAS_HEIGHT
    image = image_cls.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = draw_cls.Draw(image)
    caption = text.replace(r"\N", "\n")
    font = _fit_multiline_font(
        draw=draw,
        font_cls=font_cls,
        font_name=font_name,
        text=caption,
        sizes=[84, 76, 68, 60, 52],
        max_width=width - 110,
        max_height=300,
        spacing=12,
        stroke_width=6,
    )
    bbox = draw.multiline_textbbox((0, 0), caption, font=font, spacing=12, stroke_width=6)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    pad_x = 44
    pad_y = 30
    box_width = min(width - 80, text_width + pad_x * 2)
    box_height = text_height + pad_y * 2
    box_left = (width - box_width) // 2
    box_top = 1500
    box_right = box_left + box_width
    box_bottom = box_top + box_height
    # Slim translucent backdrop instead of a heavy grey pill.
    draw.rounded_rectangle(
        (box_left, box_top, box_right, box_bottom),
        radius=28,
        fill=(0, 0, 0, 110),
    )
    text_left = (width - text_width) // 2
    text_top = box_top + pad_y - bbox[1]
    draw.multiline_text(
        (text_left, text_top),
        caption,
        font=font,
        fill=(255, 255, 255, 255),
        anchor=None,
        align="center",
        spacing=12,
        stroke_width=6,
        stroke_fill=(0, 0, 0, 255),
    )
    image.save(png_path)


def _write_title_png(
    png_path: Path,
    title: str,
    font_name: str,
    accent_color: str,
    brand_name: str | None,
    logo_path: Path | None,
    image_cls: object,
    draw_cls: object,
    font_cls: object,
) -> None:
    width = CANVAS_WIDTH
    height = CANVAS_HEIGHT
    image = image_cls.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = draw_cls.Draw(image)
    accent = _parse_hex_color(accent_color, (215, 240, 95))

    _draw_top_scrim(image, image_cls, TITLE_SCRIM_HEIGHT)

    title_lines = _wrap_title(title)
    for size in [88, 80, 72, 64, 56]:
        font = _load_caption_font(font_cls, font_name, size)
        bbox = draw.multiline_textbbox((0, 0), title_lines, font=font, spacing=16, stroke_width=3)
        if bbox[2] - bbox[0] <= width - 96 and bbox[3] - bbox[1] <= 280:
            break

    bbox = draw.multiline_textbbox((0, 0), title_lines, font=font, spacing=16, stroke_width=3)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    text_left = (width - text_width) // 2
    text_top = 96 - bbox[1]

    draw.multiline_text(
        (text_left, text_top),
        title_lines,
        font=font,
        fill=(255, 255, 255, 255),
        align="center",
        spacing=16,
        stroke_width=4,
        stroke_fill=(0, 0, 0, 235),
    )

    # Short accent underline beneath the headline for energy.
    underline_width = min(text_width, 260)
    underline_left = (width - underline_width) // 2
    underline_top = text_top + bbox[1] + text_height + 26
    draw.rounded_rectangle(
        (underline_left, underline_top, underline_left + underline_width, underline_top + 10),
        radius=5,
        fill=(*accent, 255),
    )

    if brand_name:
        _draw_brand_logo(
            image=image,
            draw=draw,
            image_cls=image_cls,
            font_cls=font_cls,
            brand_name=brand_name,
            logo_path=logo_path,
            font_name=font_name,
        )
    image.save(png_path)


def _draw_top_scrim(image: object, image_cls: object, scrim_height: int) -> None:
    """Soft top-down dark gradient so the headline stays legible over the blur."""
    gradient = image_cls.new("L", (1, scrim_height), 0)
    for y in range(scrim_height):
        # Opaque at the very top, fading to transparent at the bottom edge.
        alpha = int(205 * (1 - y / scrim_height) ** 1.4)
        gradient.putpixel((0, y), alpha)
    alpha_mask = gradient.resize((CANVAS_WIDTH, scrim_height))
    scrim = image_cls.new("RGBA", (CANVAS_WIDTH, scrim_height), (0, 0, 0, 255))
    scrim.putalpha(alpha_mask)
    image.alpha_composite(scrim, (0, 0))


def _wrap_title(title: str) -> str:
    clean = " ".join(title.split())
    if not clean:
        return "Khoảnh khắc đáng chú ý"
    return "\n".join(textwrap.wrap(clean, width=22, max_lines=3, placeholder="..."))


def _draw_brand_logo(
    image: object,
    draw: object,
    image_cls: object,
    font_cls: object,
    brand_name: str,
    logo_path: Path | None,
    font_name: str,
) -> None:
    logo_size = 82
    left = CANVAS_WIDTH - logo_size - 40
    top = VIDEO_TOP + 28
    if logo_path and logo_path.exists():
        try:
            logo = image_cls.open(logo_path).convert("RGBA")
            logo.thumbnail((logo_size, logo_size))
            image.alpha_composite(logo, (left + (logo_size - logo.width) // 2, top + (logo_size - logo.height) // 2))
            return
        except Exception:
            pass

    draw.ellipse((left, top, left + logo_size, top + logo_size), fill=(255, 255, 255, 240))
    draw.ellipse((left + 5, top + 5, left + logo_size - 5, top + logo_size - 5), fill=(0, 120, 45, 255))
    logo_font = _load_caption_font(font_cls, font_name, 20)
    small_font = _load_caption_font(font_cls, font_name, 14)
    draw.text((left + 12, top + 21), "THVL", font=logo_font, fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 180))
    draw.text((left + 19, top + 46), "PHIM", font=small_font, fill=(255, 255, 255, 255))
    name_font = _load_caption_font(font_cls, font_name, 28)
    draw.text((54, 1368), brand_name, font=name_font, fill=(255, 255, 255, 230), stroke_width=1, stroke_fill=(0, 0, 0, 160))


def _ffmpeg_color(color: str) -> str:
    clean = color.strip()
    if clean.startswith("#") and len(clean) == 7:
        return "0x" + clean[1:]
    if clean.startswith("0x") and len(clean) == 8:
        return clean
    return "0x123D18"


def _parse_hex_color(color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    clean = color.strip()
    if clean.startswith("0x"):
        clean = "#" + clean[2:]
    if not clean.startswith("#") or len(clean) != 7:
        return fallback
    try:
        return int(clean[1:3], 16), int(clean[3:5], 16), int(clean[5:7], 16)
    except ValueError:
        return fallback


def _load_caption_font(font_cls: object, font_name: str, size: int) -> object:
    candidates = [
        font_name,
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in candidates:
        try:
            return font_cls.truetype(candidate, size=size)
        except OSError:
            continue
    return font_cls.load_default(size=size)


def _fit_multiline_font(
    draw: object,
    font_cls: object,
    font_name: str,
    text: str,
    sizes: list[int],
    max_width: int,
    max_height: int,
    spacing: int,
    stroke_width: int,
) -> object:
    font = _load_caption_font(font_cls, font_name, sizes[-1])
    for size in sizes:
        candidate = _load_caption_font(font_cls, font_name, size)
        bbox = draw.multiline_textbbox((0, 0), text, font=candidate, spacing=spacing, stroke_width=stroke_width)
        if bbox[2] - bbox[0] <= max_width and bbox[3] - bbox[1] <= max_height:
            return candidate
        font = candidate
    return font
