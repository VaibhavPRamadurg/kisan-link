"""CLI utility to pull daily verified mandi prices from Agmarknet (data.gov.in).

Usage:
    cd backend && ../.venv/bin/python -m app.scripts.sync_agmarknet
    cd backend && ../.venv/bin/python -m app.scripts.sync_agmarknet --state Karnataka --limit 200
"""

import argparse
import sys

from app.core.database import SessionLocal
from app.core.errors import AppError
from app.domains.pricing.agmarknet import sync_agmarknet_observations
from app.domains.pricing.schemas import AgmarknetSyncRequest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sync daily verified wholesale mandi prices from Agmarknet (data.gov.in)."
    )
    parser.add_argument("--state", default=None, help="Optional state filter (e.g. Karnataka)")
    parser.add_argument("--district", default=None, help="Optional district filter (e.g. Belgaum)")
    parser.add_argument("--commodity", default=None, help="Optional commodity filter (e.g. Tomato)")
    parser.add_argument("--limit", type=int, default=200, help="Max records to fetch (1..500)")
    args = parser.parse_args()

    payload = AgmarknetSyncRequest(
        state=args.state,
        district=args.district,
        commodity=args.commodity,
        limit=args.limit,
    )

    with SessionLocal() as db:
        try:
            summary = sync_agmarknet_observations(db, actor=None, payload=payload)
        except AppError as exc:
            print(f"Agmarknet sync failed ({exc.code}): {exc.message}", file=sys.stderr)
            sys.exit(1)

    print(
        f"Agmarknet sync complete ({summary.source_name}): "
        f"fetched={summary.fetched_records}, matched={summary.matched_records}, "
        f"inserted={summary.inserted_observations}, duplicates={summary.skipped_duplicates}, "
        f"invalid={summary.skipped_invalid}"
    )
    if summary.unmatched_commodities:
        print(f"Unmatched commodities (sample): {', '.join(summary.unmatched_commodities[:10])}")


if __name__ == "__main__":
    main()
