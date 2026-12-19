"""Settings from environment (and the gitignored .env at repo root). Dev and test are fully isolated:
separate database file, file directory, job queue (lives in that database) and ports."""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
APP_VERSION = "0.9.0"


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split(" #", 1)[0].split("\t#", 1)[0]      # allow trailing comments
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=3).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


@dataclass(frozen=True)
class Settings:
    env: str
    port: int
    var_dir: Path
    db_path: Path
    files_dir: Path
    asr_engine: str          # faster_whisper | none
    asr_model_dir: Path
    asr_model_name: str
    tts_engine: str          # auto | doubao | macos_say | none
    tts_voice_zh: str
    tts_voice_en: str
    volc_tts_configured: bool
    llm_configured: bool
    admin_token: str
    rate_limit_per_min: int
    speech_rate_limit_per_min: int
    audio_ttl_hours: int
    max_upload_bytes: int
    max_audio_seconds: int
    api_base_for_worker: str
    git_sha: str
    version: str = APP_VERSION


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_dotenv()
    env = os.environ.get("APP_ENV", "development")
    default_port = 9123 if env == "test" else 8123
    port = int(os.environ.get("API_PORT", default_port))
    var_dir = Path(os.environ.get("VAR_DIR", str(ROOT / "var" / ("test" if env == "test" else "dev"))))
    model_name = os.environ.get("ASR_MODEL", "small")
    return Settings(
        env=env,
        port=port,
        var_dir=var_dir,
        db_path=var_dir / "app.sqlite",
        files_dir=var_dir / "files",
        asr_engine=os.environ.get("ASR_ENGINE", "faster_whisper"),
        asr_model_dir=Path(os.environ.get("ASR_MODEL_DIR", str(BACKEND / "models" / f"faster-whisper-{model_name}"))),
        asr_model_name=f"faster-whisper-{model_name}",
        tts_engine=os.environ.get("TTS_ENGINE", "auto").strip() or "auto",
        tts_voice_zh=os.environ.get("TTS_VOICE_ZH", "Tingting"),
        tts_voice_en=os.environ.get("TTS_VOICE_EN", "Samantha"),
        volc_tts_configured=bool(os.environ.get("VOLC_TTS_API_KEY")),
        llm_configured=bool(os.environ.get("SAIG_API_KEY") and os.environ.get("SAIG_BASE_URL")),
        admin_token=os.environ.get("ADMIN_TOKEN", ""),
        rate_limit_per_min=int(os.environ.get("RATE_LIMIT_PER_MIN", "120")),
        speech_rate_limit_per_min=int(os.environ.get("SPEECH_RATE_LIMIT_PER_MIN", "30")),
        audio_ttl_hours=int(os.environ.get("AUDIO_TTL_HOURS", "24")),
        max_upload_bytes=int(os.environ.get("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024))),
        max_audio_seconds=int(os.environ.get("MAX_AUDIO_SECONDS", "60")),
        api_base_for_worker=os.environ.get("WORKER_API_BASE", f"http://127.0.0.1:{port}"),
        git_sha=_git_sha(),
    )
