# NOTE: This is a local one-off maintenance script, not part of the deployed app.
"""
One-time script to upload dissertation specimen images to Supabase Storage
and update the specimens table with their public URLs.

Requires optional script dependencies: pip install -r requirements-scripts.txt

Usage:
    python scripts/upload_images.py --source-dir /path/to/dissertation
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

BUCKET = "specimens"

SPECIMEN_IMAGES: list[tuple[str, str, str, str]] = [
    ("Leaves", "Akondo_S.jpg", "leaves/akondo.jpg", "spc_akondo"),
    ("Leaves", "Guava_S.jpg", "leaves/guava.jpg", "spc_guava"),
    ("Leaves", "Lamiaceae.jpg", "leaves/lamiaceae.jpg", "spc_lamiaceae"),
    ("Leaves", "MAngo_S.jpg", "leaves/mango.jpg", "spc_mango"),
    ("Leaves", "Maple.jpg", "leaves/maple.jpg", "spc_maple"),
    ("Leaves", "Monoon Longifolium_S.jpg", "leaves/monoon-longifolium.jpg", "spc_monoon"),
    ("Leaves", "Peepal_S.jpg", "leaves/peepal.jpg", "spc_peepal"),
    ("Coastlines", "coastline1.png", "coastlines/coastline-1.png", "spc_coast1"),
    ("Coastlines", "coastline3.png", "coastlines/coastline-3.png", "spc_coast3"),
    ("Coastlines", "coastline4.png", "coastlines/coastline-4.png", "spc_coast4"),
    ("Coastlines", "coastline5.png", "coastlines/coastline-5.png", "spc_coast5"),
]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Upload specimen images to Supabase Storage and update image_url."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Path to the dissertation folder containing Samples/{Leaves,Coastlines} "
        "(defaults to DISSERTATION_DIR env var).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    args = parse_args(argv)

    source_dir = args.source_dir or (
        Path(os.getenv("DISSERTATION_DIR", "")) if os.getenv("DISSERTATION_DIR") else None
    )
    if source_dir is None or not source_dir.is_dir():
        print(
            "ERROR: Pass --source-dir pointing to the folder containing Samples/ "
            "(or set DISSERTATION_DIR).",
            file=sys.stderr,
        )
        return 1

    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    if supabase_url.endswith("/rest/v1"):
        supabase_url = supabase_url[: -len("/rest/v1")]
    supabase_service_key = os.getenv("SUPABASE_SERVICE_KEY", "")
    if not supabase_url or not supabase_service_key:
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_KEY must be set.", file=sys.stderr)
        return 1

    print(f"Supabase URL: {supabase_url}")
    print(f"Bucket:       {BUCKET}")
    print(f"Images:       {len(SPECIMEN_IMAGES)}")
    print(f"Source dir:   {source_dir}")
    print("-" * 60)

    supabase = create_client(supabase_url, supabase_service_key)

    for subdir, filename, storage_path, specimen_id in SPECIMEN_IMAGES:
        local_path = source_dir / "Samples" / subdir / filename
        try:
            if not local_path.is_file():
                print(f"[FAIL] {specimen_id} -> ERROR: File not found: {local_path}")
                continue

            file_bytes = local_path.read_bytes()
            ext = local_path.suffix.lower()
            content_type = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"

            supabase.storage.from_(BUCKET).upload(
                path=storage_path,
                file=file_bytes,
                file_options={"content-type": content_type, "upsert": "true"},
            )

            public_url = f"{supabase_url}/storage/v1/object/public/{BUCKET}/{storage_path}"
            supabase.table("specimens").update({"image_url": public_url}).eq(
                "id", specimen_id
            ).execute()

            print(f"[OK] {specimen_id} -> {public_url}")

        except Exception as exc:
            print(f"[FAIL] {specimen_id} -> ERROR: {exc}")

    print("-" * 60)
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
