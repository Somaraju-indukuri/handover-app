import re
from datetime import date
from pathlib import Path
from typing import Literal

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator

from app.confluence import create_handover, search_handovers, get_handover

app = FastAPI(title="Handover App")
STATIC = Path(__file__).parent / "static"


class Handover(BaseModel):
    ticket: str
    summary: str
    resolution: str = ""
    pending: str = ""
    application: str = ""
    shift: Literal["Morning", "Evening", "Night"]
    severity: Literal["P1", "P2", "P3", "P4"]
    status: Literal["Resolved", "Pending", "Escalated"]
    date: str | None = None

    @field_validator("ticket")
    @classmethod
    def check_ticket(cls, v):
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{3,4}\d{5,10}", v):
            raise ValueError("Ticket should look like INC0012345")
        return v


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/handover")
def create(h: Handover):
    data = h.model_dump()
    data["date"] = h.date or date.today().isoformat()
    try:
        page_id = create_handover(data)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 400:
            raise HTTPException(409, "A handover with this date and ticket already exists")
        raise HTTPException(502, "Confluence error")
    return {"id": page_id}


@app.get("/handover")
def search(q: str | None = None, label: str | None = None):
    return search_handovers(q=q, label=label)


@app.get("/handover/{page_id}")
def read(page_id: str):
    return get_handover(page_id)