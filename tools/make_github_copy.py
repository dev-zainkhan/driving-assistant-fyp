"""Make (or refresh) the GitHub copy of the project: backend + shared client + Next.js + videos.

Run:  .venv\\Scripts\\python.exe tools\\make_github_copy.py
Output folder: github-repo\\ (its own git repository). Files that only the local team needs
(database, OCR models, datasets, old pitch media) are left out; HANDOFF.md, CLAUDE.md, CONTEXT.md are in.
"""
from __future__ import annotations


import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "github-repo"
TEMPLATES = ROOT / "tools" / "github_repo"
SKIP = shutil.ignore_patterns("node_modules", ".next", "dist", "__pycache__", ".pytest_cache", "*.pyc", "data", "easyocr", "build", ".dart_tool", ".idea", "*.iml", "pitch",
                              ".gradle", ".cxx", "Pods", "local.properties", ".kotlin")


def copy_dir(src: str, dst: str | None = None) -> None:
    target = OUT / (dst or src)
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / src, target, ignore=SKIP)


def copy_file(src: Path, dst: str) -> None:
    target = OUT / dst
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, target)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    copy_dir("server")
    copy_dir("clients/shared")
    copy_dir("clients/nextjs-web")
    copy_dir("clients/flutter_app")
    copy_dir("clients/react-web")
    copy_dir("clients/react-native")  # React Native CLI app (since 2026-12-12)
    copy_dir("docs")

    copy_file(ROOT / "clients/package.json", "clients/package.json")  # with the React workspace (since 2026-12-09)
    copy_file(ROOT / "clients/.prettierrc.json", "clients/.prettierrc.json")

    # Full context for a new Claude Code session (since 2026-12-09): it starts with HANDOFF.md.
    for f in ("HANDOFF.md", "CLAUDE.md", "CONTEXT.md", "Driving_Assistant_Presentation_constant_layout.pptx"):
        copy_file(ROOT / f, f)
    copy_file(ROOT / "docs/pitch/Driving Assistant Pitch.pptx", "docs/pitch/Driving Assistant Pitch.pptx")
    if (OUT / "tools").exists():
        shutil.rmtree(OUT / "tools")
    shutil.copytree(ROOT / "tools", OUT / "tools", ignore=shutil.ignore_patterns("__pycache__", "anim3", "news", "realnews2", "_f", "*.mp4"))

    for f in ("DESIGN.md", "server.bat", "start_server.bat", "start_test_server.bat", "stop_server.bat",
              "nextjs.bat", "start_nextjs.bat", "stop_nextjs.bat", "run_server.bat", "run_nextjs.bat", "run_fake_cameras.bat"):
        copy_file(ROOT / f, f)
    for f in ("README.md", "AGENTS.md", "setup.bat", "start.bat", "setup_cpu.bat", "setup_gpu.bat", "run_tests.bat"):
        copy_file(TEMPLATES / f, f)
    copy_file(TEMPLATES / "gitignore.txt", ".gitignore")
    copy_file(TEMPLATES / "AGENTS.md", ".github/copilot-instructions.md")  # GitHub Copilot reads this file

    # videos: the 640x360 copy of abc.mp4 (made by backup mode) and the four test videos
    cached = sorted((ROOT / "server/data/video_cache").glob("abc-*-640x360.mp4"))
    if cached:
        copy_file(cached[-1], "videos/abc.mp4")
    for cam in ("front", "left", "right", "back", "board_demo"):
        copy_file(ROOT / f"videos/test/{cam}.webm", f"videos/test/{cam}.webm")

    ignored = {".git", ".venv", "node_modules", ".next"}
    files = [p for p in OUT.rglob("*") if p.is_file() and not ignored & set(p.parts)]
    big = [p for p in files if p.stat().st_size > 95_000_000]
    if big:
        raise SystemExit(f"files too big for GitHub (100 MB limit): {big}")
    total = sum(p.stat().st_size for p in files)
    print(f"github copy ready: {OUT} ({total / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
