from datetime import date
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests

from pathlib import Path
from fastapi.responses import FileResponse

from app.confluence import create_handover, search_handovers, get_handover

app = FastAPI(title="Handover App")
STATIC = Path(__file__).parent / "static"



class Handover(BaseModel):
    ticket: str
    summary: str
    resolution: str
    date: str | None = None   # defaults to today



@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")

@app.post("/handover")
def create(h: Handover):
    d = h.date or date.today().isoformat()
    try:
        page_id = create_handover(h.ticket, h.summary, h.resolution, d)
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