# NOTE: This is a local one-off maintenance script, not part of the deployed app.
"""
One-time script to backfill empty array columns in the Supabase 'specimens' table
and update fractal_dimension/r_squared/intercept with freshly computed values
when the delta is within --max-delta (default 0.05), unless --force is passed.

Requires optional script dependencies: pip install -r requirements-scripts.txt
Note: /api/v1/analyze defaults to 10 requests/minute, while there are 11 specimens.
Raise ANALYSIS_RATE_LIMIT_PER_MINUTE locally or pass --delay when running all 11.

Usage:
    python scripts/backfill_db.py --source-dir /path/to/dissertation
"""

import argparse
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from supabase import create_client

DEFAULT_API_URL = "http://127.0.0.1:8000/api/v1/analyze"
REQUEST_TIMEOUT_SECONDS = 30

SPECIMEN_FILES: list[tuple[str, str, str]] = [
    ("Leaves", "Akondo_S.jpg", "spc_akondo"),
    ("Leaves", "Guava_S.jpg", "spc_guava"),
    ("Leaves", "Lamiaceae.jpg", "spc_lamiaceae"),
    ("Leaves", "MAngo_S.jpg", "spc_mango"),
    ("Leaves", "Maple.jpg", "spc_maple"),
    ("Leaves", "Monoon Longifolium_S.jpg", "spc_monoon"),
    ("Leaves", "Peepal_S.jpg", "spc_peepal"),
    ("Coastlines", "coastline1.png", "spc_coast1"),
    ("Coastlines", "coastline3.png", "spc_coast3"),
    ("Coastlines", "coastline4.png", "spc_coast4"),
    ("Coastlines", "coastline5.png", "spc_coast5"),
]


def _content_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backfill Supabase specimen metrics from the local FastAPI /analyze endpoint."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Path to the dissertation folder containing Samples/{Leaves,Coastlines} "
        "(defaults to DISSERTATION_DIR env var).",
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help=f"Analyze endpoint URL (default: {DEFAULT_API_URL}).",
    )
    parser.add_argument(
        "--max-delta",
        type=float,
        default=0.05,
        help="Maximum allowed |computed_D - stored_D| without --force (default: 0.05).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Update rows even when |computed_D - stored_D| exceeds --max-delta.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Optional pause in seconds between API calls to stay under rate limits.",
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
    print(f"API URL:      {args.api_url}")
    print(f"Source dir:   {source_dir}")
    print("-" * 60)

    supabase = create_client(supabase_url, supabase_service_key)

    updated_count = 0
    skipped_count = 0

    for idx, (subdir, filename, specimen_id) in enumerate(SPECIMEN_FILES):
        local_path = source_dir / "Samples" / subdir / filename
        if not local_path.is_file():
            print(f"[WARN] {specimen_id}: File not found, skipping. ({local_path})")
            skipped_count += 1
            continue

        if idx > 0 and args.delay > 0:
            time.sleep(args.delay)

        try:
            res = (
                supabase.table("specimens")
                .select("fractal_dimension")
                .eq("id", specimen_id)
                .execute()
            )
            if not res.data:
                print(f"[WARN] {specimen_id}: Not found in database, skipping.")
                skipped_count += 1
                continue

            stored_d = res.data[0]["fractal_dimension"]

            with local_path.open("rb") as f:
                response = requests.post(
                    args.api_url,
                    data={"analysis_mode": "full_mask", "threshold_method": "otsu"},
                    files={"file": (local_path.name, f, _content_type_for(local_path))},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )

            if response.status_code != 200:
                print(
                    f"[FAIL] {specimen_id}: API request failed with status "
                    f"{response.status_code}. {response.text}"
                )
                continue

            data = response.json()["result"]
            computed_d = data["fractal_dimension"]
            delta = abs(computed_d - stored_d)

            print(
                f"{specimen_id}: stored D={stored_d:.4f}, "
                f"computed D={computed_d:.4f}, delta={delta:.4f}"
            )

            if delta > args.max_delta and not args.force:
                print(
                    f"  [SKIP] delta {delta:.4f} exceeds --max-delta {args.max_delta:.4f} "
                    "(pass --force to overwrite)"
                )
                skipped_count += 1
                continue

            update_data = {
                "box_sizes": data["box_sizes"],
                "box_counts": data["box_counts"],
                "log_inverse_sizes": data["log_inverse_sizes"],
                "log_counts": data["log_counts"],
                "fractal_dimension": computed_d,
                "r_squared": data["r_squared"],
                "intercept": data["intercept"],
            }
            supabase.table("specimens").update(update_data).eq("id", specimen_id).execute()
            print(f"  \033[92m[OK] Updated DB for {specimen_id}\033[0m")
            updated_count += 1

        except Exception as exc:
            print(f"[ERROR] {specimen_id}: {exc}")

    print("-" * 60)
    print(f"Summary: {updated_count} updated, {skipped_count} skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
