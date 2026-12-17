"""把项目打包成不含密钥和缓存的换机压缩包。"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT.parent / "labor_law_agent_portable.zip"

EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "env", ".runtime", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".idea", ".vscode", "dist", "output",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log"}


def should_skip(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS for part in relative.parts[:-1]):
        return True
    if path.is_dir() and path.name in EXCLUDED_DIRS:
        return True
    if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
        return True
    return path.suffix.lower() in EXCLUDED_SUFFIXES


def main() -> int:
    files = sorted(
        path for path in ROOT.rglob("*")
        if path.is_file() and not should_skip(path)
    )
    if not files:
        print("项目目录为空，未生成压缩包。")
        return 1

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        OUTPUT.unlink()

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, Path("labor_law_agent") / path.relative_to(ROOT))

    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"已生成：{OUTPUT}")
    print(f"文件数：{len(files)}，大小：{size_mb:.1f} MB")
    print("压缩包不包含 .env、.venv、.runtime、缓存和日志。")
    print("换机后解压，双击 start.bat（macOS/Linux 运行 bash start.sh），")
    print("首次启动会自动安装依赖并生成 .env，再填入你的百炼 API Key。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
