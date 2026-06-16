from __future__ import annotations

import subprocess

from backend.app.config import create_openai_client, settings


def main() -> None:
    print("Viet Short Maker setup check")
    print(f"ASR_PROVIDER={settings.asr_provider}")
    print(f"ASR_MODEL={settings.asr_model}")
    print(f"HIGHLIGHT_MODEL={settings.highlight_model}")
    print(f"MULTIMODAL_SCORING={'enabled' if settings.multimodal_scoring else 'disabled'}")
    print(f"MULTIMODAL_CANDIDATE_LIMIT={settings.multimodal_candidate_limit}")
    print(f"VISION_SCORER={settings.vision_scorer}")
    print(f"VISION_MODEL={settings.vision_model}")
    print(f"VISION_CANDIDATE_LIMIT={settings.vision_candidate_limit}")
    print(f"VISION_FRAMES_PER_CANDIDATE={settings.vision_frames_per_candidate}")
    print(f"FFMPEG_BIN={settings.ffmpeg_bin}")
    print(f"FFMPEG subtitles filter={'available' if _ffmpeg_has_filter('subtitles') else 'missing'}")
    print(f"FFMPEG overlay filter={'available' if _ffmpeg_has_filter('overlay') else 'missing'}")
    logo_status = "available" if settings.brand_logo_path and settings.brand_logo_path.exists() else "missing"
    print(f"BRAND_LOGO_PATH={logo_status}")
    print(f"OPENAI_ORG_ID={'set' if settings.openai_org_id else 'not set'}")
    print(f"OPENAI_PROJECT_ID={'set' if settings.openai_project_id else 'not set'}")

    if not settings.openai_api_key:
        print("\nOPENAI_API_KEY is empty.")
        if settings.asr_provider == "local":
            print("That is OK for local ASR. Highlight ranking will use heuristic fallback.")
        else:
            print("Add a valid API key or set ASR_PROVIDER=local.")
        return

    print(
        f"\nOPENAI_API_KEY present: prefix={settings.openai_api_key[:8]}..., "
        f"length={len(settings.openai_api_key)}"
    )
    try:
        client = create_openai_client(settings)
        models = client.models.list()
        print(f"OpenAI auth OK. Available model count: {len(models.data)}")
    except Exception as exc:
        print("OpenAI auth failed.")
        print(str(exc)[:600])


def _ffmpeg_has_filter(filter_name: str) -> bool:
    try:
        result = subprocess.run(
            [settings.ffmpeg_bin, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return any(line.split()[1:2] == [filter_name] for line in result.stdout.splitlines())


if __name__ == "__main__":
    main()
