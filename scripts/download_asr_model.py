"""Download the open-source faster-whisper ASR weights into backend/models (gitignored).

Model: Systran/faster-whisper-small (MIT licence, ~480 MB, CTranslate2 int8-capable).
Source: https://huggingface.co/Systran/faster-whisper-small
Free; no account or API key needed. Run once: backend/.venv/bin/python scripts/download_asr_model.py
"""
import os
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
name = os.environ.get("ASR_MODEL", "small")
target = ROOT / "backend" / "models" / f"faster-whisper-{name}"
repo = f"Systran/faster-whisper-{name}"
print(f"downloading {repo} -> {target}")
path = snapshot_download(repo_id=repo, local_dir=str(target),
                         allow_patterns=["config.json", "model.bin", "tokenizer.json", "vocabulary.*", "preprocessor_config.json"])
size = sum(p.stat().st_size for p in Path(path).rglob("*") if p.is_file())
print(f"ok {path} {size/1e6:.1f} MB")
sys.exit(0)
