#!/usr/bin/env python3
"""Step 0: probe the runtime (stdlib only, package size)."""
import argparse, json, platform, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", default=str(Path(__file__).resolve().parents[1]))
    a = ap.parse_args()
    skill = Path(a.skill).resolve()
    files = [p for p in skill.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    print(json.dumps({"python": sys.version.split()[0], "platform": platform.platform(),
                      "skill_dir": str(skill), "skill_files": len(files),
                      "skill_bytes": sum(p.stat().st_size for p in files),
                      "third_party": "none (stdlib only)"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
