#!/usr/bin/env python3
"""Step 0: probe the runtime before touching case material."""
import argparse, json, os, platform, shutil, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--work", default="")
    ap.add_argument("--input", default="")
    a = ap.parse_args()
    skill = Path(a.skill).resolve()
    files = [p for p in skill.rglob("*") if p.is_file()]
    text_ext = {".md", ".json", ".py", ".txt", ".csv", ".yaml", ".yml", ".toml"}
    text_files = [p for p in files if p.suffix.lower() in text_ext]
    info = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cwd": os.getcwd(),
        "skill_dir": str(skill),
        "skill_files": len(files),
        "skill_text_files": len(text_files),
        "skill_bytes": sum(p.stat().st_size for p in files),
        "third_party": "none (stdlib only)",
        "git": shutil.which("git") or "",
    }
    if a.input:
        inp = Path(a.input)
        info["input_exists"] = inp.exists()
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0 if info["skill_files"] <= 50 and info["skill_bytes"] <= 2_000_000 else 1


if __name__ == "__main__":
    sys.exit(main())
