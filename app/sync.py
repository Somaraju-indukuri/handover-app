"""Pull incidents from ServiceNow and publish them to a shift on Confluence.

Used by the API endpoint and runnable on its own for scheduled jobs:

    python -m app.sync --shift Morning [--date 2026-12-16]
"""
import argparse
import sys
from datetime import date

import requests
from pydantic import ValidationError

from app.confluence import SHIFTS, Conflict, save_shift
from app.models import ShiftIn
from app.service_now import (ServiceNowAuthError, ServiceNowConfigurationError,
                             ServiceNowDataError, get_active_incidents)


class ConfluenceSaveError(Exception):
    pass


def _describe(error: ValidationError):
    first = error.errors()[0]
    where = first.get("loc", ())
    row = where[1] if len(where) > 1 and where[0] == "rows" else None
    message = first.get("msg", "invalid value").removeprefix("Value error, ")
    return f"row {row + 1}: {message}" if isinstance(row, int) else message


def fetch_shift_rows():
    """ServiceNow incidents as validated handover rows."""
    try:
        return ShiftIn(rows=get_active_incidents()).rows
    except ValidationError as exc:
        raise ServiceNowDataError(
            f"A ServiceNow incident could not be imported ({_describe(exc)})"
        ) from exc


def sync_shift(day: date, shift: str) -> int:
    """Replace a shift's entries with current ServiceNow incidents; returns the count.

    Nothing is written to Confluence unless every incident is valid.
    """
    if shift not in SHIFTS:
        raise ValueError(f"Shift must be one of {SHIFTS}")
    rows = fetch_shift_rows()
    try:
        save_shift(day, shift, [row.model_dump() for row in rows])
    except requests.RequestException as exc:
        raise ConfluenceSaveError("Confluence error while saving the imported incidents") from exc
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shift", required=True, choices=SHIFTS)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(),
                        help="YYYY-MM-DD, defaults to today")
    args = parser.parse_args(argv)

    try:
        count = sync_shift(args.date, args.shift)
    except Conflict:
        print("Someone else saved this page at the same time; run again", file=sys.stderr)
        return 1
    except (ServiceNowConfigurationError, ServiceNowAuthError, ServiceNowDataError,
            ConfluenceSaveError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except requests.RequestException:
        print("Could not retrieve incidents from ServiceNow", file=sys.stderr)
        return 1
    print(f"Imported {count} incident{'s' if count != 1 else ''} into "
          f"{args.date.isoformat()} {args.shift}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
