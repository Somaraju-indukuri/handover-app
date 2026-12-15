import re
from datetime import date
from pathlib import Path
from app.servicenow import pull_incidents
from typing import Literal
from app.confluence import (SHIFTS, Conflict, get_shift, save_shift,
                            search_handovers, search_incidents, get_handover)

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator, model_validator

from app.confluence import (SHIFTS, Conflict, get_shift, save_shift,
                            search_handovers, get_handover)

app = FastAPI(title="Handover App")
STATIC = Path(__file__).parent / "static"


class Row(BaseModel):
    priority: Literal["P1", "P2", "P3", "P4"]
    incident: str
    ci: str = ""
    status: str
    next_action: str = ""
    assignee: str = ""
    state: Literal["open", "resolved"] = "open"
    root_cause: str = ""
    fix: str = ""

    @field_validator("incident")
    @classmethod
    def check_incident(cls, v):
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3,4}\d{5,10}", v):
            raise ValueError("Incident number should look like INC0012345")
        return v

    @model_validator(mode="after")
    def check_rest(self):
        if not self.ci.strip():
            raise ValueError("Configuration item (service name) is required")
        if not self.assignee.strip():
            raise ValueError("Assigned To is required")
        if self.state == "resolved" and not (self.root_cause.strip() and self.fix.strip()):
            raise ValueError("Root cause and fix are required when resolving")
        return self

class ShiftIn(BaseModel):
    rows: list[Row]

    @model_validator(mode="after")
    def no_duplicates(self):
        nums = [r.incident for r in self.rows]
        if len(nums) != len(set(nums)):
            raise ValueError("Same incident number appears twice in this shift")
        return self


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

@app.get("/pull")
def pull():
    try:
        return pull_incidents()
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        raise HTTPException(502, f"ServiceNow returned {code}")
    except requests.RequestException:
        raise HTTPException(502, "Could not reach ServiceNow")

@app.put("/shift/{day}/{shift}")
def write_shift(day: str, shift: str, body: ShiftIn):
    try:
        save_shift(_day(day), _shift(shift), [r.model_dump() for r in body.rows])
    except Conflict:
        raise HTTPException(409, "Someone else saved at the same time, reload and try again")
    except requests.HTTPError:
        raise HTTPException(502, "Confluence error")
    return {"ok": True}


@app.get("/handover")
def search(q: str | None = None, label: str | None = None):
    return search_handovers(q=q, label=label)


@app.get("/handover/{page_id}")
def read(page_id: str):
    return get_handover(page_id)

@app.get("/search")
def search_incident_rows(q: str):
    try:
        return search_incidents(q)
    except requests.HTTPError:
        raise HTTPException(502, "Confluence error")

@app.get("/tesing")
def hello_func():
    return "Hello Man Its Working"