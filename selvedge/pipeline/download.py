"""Prepare the Amazon Reviews 2023 files used by Selvedge.

If the category files are already present in ``data/raw`` (plain JSONL or
gzipped JSONL), they are used as-is. Otherwise the raw files are downloaded
from Hugging Face.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import IO, ContextManager

from huggingface_hub import hf_hub_download

from pipeline.config import Settings, get_settings


def open_text(path: Path) -> ContextManager[IO[str]]:
    """Open plain or gzip-compressed text transparently."""

    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def ensure_dataset_file(
    settings: Settings,
    *,
    local_name: str,
    remote_name: str,
) -> Path:
    """Return a local dataset file, downloading it only when necessary."""

    local_path = settings.raw_dir / local_name
    if local_path.exists():
        print(f"Using existing data file: {local_path}")
        return local_path

    settings.raw_dir.mkdir(parents=True, exist_ok=True)
    downloaded = hf_hub_download(
        repo_id=settings.hf_dataset,
        filename=remote_name,
        repo_type="dataset",
        local_dir=settings.raw_dir / "amazon",
        cache_dir=settings.raw_dir / "hf-cache",
    )
    return Path(downloaded)


def find_metadata_item(path: Path, asin: str) -> dict[str, object] | None:
    """Stream the metadata and return the record for ``asin``."""

    with open_text(path) as handle:
        for line_number, line in enumerate(handle, start=1):
            if asin not in line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("parent_asin") == asin or record.get("asin") == asin:
                print(f"Found {asin} in metadata at line {line_number}.")
                return record
    return None


def main() -> None:
    settings = get_settings()
    settings.raw_dir.mkdir(parents=True, exist_ok=True)

    metadata_path = ensure_dataset_file(
        settings,
        local_name=settings.metadata_filename,
        remote_name=settings.hf_metadata_file,
    )
    print(f"Metadata: {metadata_path} ({metadata_path.stat().st_size / 1e9:.2f} GB)")

    target = find_metadata_item(metadata_path, settings.target_asin)
    status: dict[str, object] = {
        "target_asin": settings.target_asin,
        "found_in_2023": target is not None,
        "found_in_2018": None,
        "replacement_asin": settings.replacement_asin,
    }
    if target is not None:
        settings.interim_dir.mkdir(parents=True, exist_ok=True)
        (settings.interim_dir / "target_item.json").write_text(
            json.dumps(target, indent=2), encoding="utf-8"
        )
        print(f"Target item confirmed and saved to data/interim/target_item.json.")
    else:
        metadata_2018 = settings.raw_dir / settings.metadata_2018_filename
        if metadata_2018.exists():
            target_2018 = find_metadata_item(metadata_2018, settings.target_asin)
            status["found_in_2018"] = target_2018 is not None
        print(
            f"{settings.target_asin} is not in the 2023 metadata"
            + (
                " and was not found in the 2018 metadata."
                if status["found_in_2018"] is False
                else "."
            )
        )
        print(
            f"Using the documented replacement {settings.replacement_asin} "
            "for the demo product page."
        )

    settings.interim_dir.mkdir(parents=True, exist_ok=True)
    (settings.interim_dir / "target_status.json").write_text(
        json.dumps(status, indent=2), encoding="utf-8"
    )

    reviews_path = ensure_dataset_file(
        settings,
        local_name=settings.reviews_filename,
        remote_name=settings.hf_reviews_file,
    )
    print(f"Reviews: {reviews_path} ({reviews_path.stat().st_size / 1e9:.2f} GB)")


if __name__ == "__main__":
    main()
