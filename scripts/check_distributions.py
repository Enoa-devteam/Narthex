"""Check local CI packages before publishing is considered."""

import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

forbidden = {
    ".venv",
    ".mcp",
    "data",
    "state",
    "logs",
    "tmp",
    "upstream",
    "evidence",
    "node_modules",
}


def check(name: str) -> None:
    path = PurePosixPath(name.lower())
    if (
        forbidden.intersection(path.parts)
        or path.name.startswith(".env")
        or path.name.endswith(
            (".key", ".pem", ".sqlite", ".sqlite3", ".gguf", ".safetensors", ".zim", ".partial")
        )
    ):
        raise SystemExit(f"Private or runtime file in build: {name}")


def main(directory: Path) -> None:
    (wheel,) = directory.glob("*.whl")
    (source,) = directory.glob("*.tar.gz")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if "zim_pro/web/index.html" not in names:
            raise SystemExit("Missing compiled web application")
        for name in names:
            check(name)
    with tarfile.open(source) as archive:
        for name in archive.getnames():
            check(name)
    print("Checked", wheel.name, source.name)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
