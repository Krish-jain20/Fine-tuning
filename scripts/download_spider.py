"""Download the official Spider archive and unpack the parts this project uses.

    python -m scripts.download_spider

Source: the Google Drive file from https://yale-lily.github.io/spider (about 206 MB).
License: CC BY-SA 4.0.
"""

import argparse
import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

URL = (
    "https://drive.usercontent.google.com/download"
    "?id=1403EGqzIDoHMdQF4c9Bkyl7dZLZ5Wt6J&export=download&confirm=t"
)
SHA256 = "00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b"
JSON_FILES = {"train_spider.json", "dev.json"}


def is_needed(name: str) -> bool:
    """Keep the two question files and the databases, and skip Spider's own hidden test set."""
    parts = PurePosixPath(name).parts
    if ".." in parts or not parts or parts[0] != "spider_data":
        return False
    if len(parts) == 2:
        return parts[1] in JSON_FILES
    return len(parts) == 4 and parts[1] == "database" and parts[3] == f"{parts[2]}.sqlite"


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("raw"))
    raw = parser.parse_args().raw
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / "spider.zip"

    if not archive.exists():
        partial = archive.with_suffix(".part")
        print("Downloading Spider...")
        with urllib.request.urlopen(URL, timeout=60) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        partial.rename(archive)
    if sha256(archive) != SHA256:
        raise SystemExit(f"{archive} is not the expected file. Delete it and try again.")

    with zipfile.ZipFile(archive) as spider:
        members = [name for name in spider.namelist() if is_needed(name)]
        spider.extractall(raw, members)
    print(f"Unpacked {len(members)} files into {raw / 'spider_data'}")


if __name__ == "__main__":
    main()
