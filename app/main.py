from datetime import date
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.confluence import (SHIFTS, Conflict, get_shift, save_shift,
                            search_handovers, get_handover)
from app.models import ShiftIn
from app.service_now import (ServiceNowAuthError, ServiceNowConfigurationError,
                             ServiceNowDataError)
from app.sync import ConfluenceSaveError, sync_shift

app = FastAPI(title="Handover App")
STATIC = Path(__file__).parent / "static"


def _day(s):
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(422, "Date must be YYYY-MM-DD")


def _shift(s):
    if s not in SHIFTS:
        raise HTTPException(422, f"Shift must be one of {SHIFTS}")
    return s


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/shift/{day}/{shift}")
def read_shift(day: str, shift: str):
    try:
        return get_shift(_day(day), _shift(shift))
    except requests.HTTPError:
        raise HTTPException(502, "Confluence error")


@app.put("/shift/{day}/{shift}")
def write_shift(day: str, shift: str, body: ShiftIn):
    try:
        save_shift(_day(day), _shift(shift), [r.model_dump() for r in body.rows])
    except Conflict:
        raise HTTPException(409, "Someone else saved at the same time, reload and try again")
    except requests.HTTPError:
        raise HTTPException(502, "Confluence error")
    return {"ok": True}


@app.post("/shift/{day}/{shift}/sync/service-now")
def sync_service_now(day: str, shift: str):
    try:
        count = sync_shift(_day(day), _shift(shift))
    except ServiceNowConfigurationError as exc:
        raise HTTPException(503, str(exc))
    except (ServiceNowAuthError, ServiceNowDataError, ConfluenceSaveError) as exc:
        raise HTTPException(502, str(exc))
    except Conflict:
        raise HTTPException(409, "Someone else saved at the same time, reload and try again")
    except requests.RequestException:
        raise HTTPException(502, "Could not retrieve incidents from ServiceNow")
    return {"ok": True, "count": count}


@app.get("/handover")
def search(q: str | None = None, label: str | None = None):
    return search_handovers(q=q, label=label)


@app.get("/handover/{page_id}")
def read(page_id: str):
    return get_handover(page_id)