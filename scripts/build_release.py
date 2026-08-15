"""构建麦麦指令小抄发行包。"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import json


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PACKAGE_DIR_NAME = "MaiBot_command_help"
ROOT_FILES = {
    "_manifest.json",
    "plugin.py",
    "catalog.py",
    "config_models.py",
    "config.example.toml",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SUPPORT.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "requirements.txt",
}
DIRECTORIES = {"i18n"}


def main() -> None:
    manifest = json.loads((ROOT / "_manifest.json").read_text(encoding="utf-8"))
    version = str(manifest["version"])
    archive_path = DIST / f"MaiBot-command-help-v{version}.zip"
    files = collect_files()
    missing = [str(path.relative_to(ROOT)) for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError("发行文件缺失：" + "、".join(missing))
    DIST.mkdir(parents=True, exist_ok=True)
    if archive_path.exists():
        archive_path.unlink()
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for source in files:
            archive.write(source, Path(PACKAGE_DIR_NAME) / source.relative_to(ROOT))
    digest = sha256(archive_path.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS.txt").write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    print(f"已生成 {archive_path}")
    print(f"SHA256 {digest}")


def collect_files() -> list[Path]:
    files = [ROOT / name for name in sorted(ROOT_FILES)]
    for directory_name in sorted(DIRECTORIES):
        files.extend(
            path
            for path in sorted((ROOT / directory_name).rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".pyo"}
        )
    return files


if __name__ == "__main__":
    main()
