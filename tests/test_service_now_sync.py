from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import service_now, sync
from app.main import app


def incident(number, priority="2 - High", ci="Payments API", assignee="Ana Lee"):
    return {
        "number": {"value": number, "display_value": number},
        "priority": {"value": priority[0], "display_value": priority},
        "state": {"value": "2", "display_value": "In Progress"},
        "short_description": {"value": "DB timeouts", "display_value": "DB timeouts"},
        "work_notes": {"value": "Watching pool", "display_value": "Watching pool"},
        "assigned_to": {"value": "abc" if assignee else "", "display_value": assignee},
        "cmdb_ci": {"value": "def" if ci else "", "display_value": ci},
    }


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(str(self.status_code))


@pytest.fixture
def snow(monkeypatch):
    monkeypatch.setenv("SNOW_INSTANCE", "https://dev.service-now.test")
    monkeypatch.setenv("SNOW_USERNAME", "svc")
    monkeypatch.setenv("SNOW_PASSWORD", "pw")
    calls = []
    pages = []

    def fake_get(self, url, params, timeout):
        calls.append({"url": url, "params": params, "auth": self.auth})
        return pages.pop(0)

    monkeypatch.setattr("requests.Session.get", fake_get)
    return pages, calls


@pytest.fixture
def saved(monkeypatch):
    out = []
    monkeypatch.setattr(sync, "save_shift", lambda d, s, rows: out.append((d, s, rows)))
    return out


def test_maps_incidents_with_placeholders(snow):
    pages, calls = snow
    pages.append(FakeResponse(200, {"result": [incident("INC0010001", ci="", assignee="")]}))

    rows = service_now.get_active_incidents()

    assert rows == [{
        "priority": "P2", "incident": "INC0010001", "ci": "Not specified",
        "status": "In Progress - DB timeouts", "next_action": "Watching pool",
        "assignee": "Unassigned", "state": "open", "root_cause": "", "fix": "",
    }]
    assert calls[0]["url"] == "https://dev.service-now.test/api/now/table/incident"
    assert calls[0]["auth"] == ("svc", "pw")


def test_pages_through_results(snow, monkeypatch):
    monkeypatch.setattr(service_now, "PAGE_SIZE", 2)
    pages, calls = snow
    pages += [
        FakeResponse(200, {"result": [incident("INC0010001"), incident("INC0010002")]}),
        FakeResponse(200, {"result": [incident("INC0010003")]}),
    ]
    assert len(service_now.get_active_incidents()) == 3
    assert [c["params"]["sysparm_offset"] for c in calls] == ["0", "2"]


def test_refuses_partial_import(snow, monkeypatch):
    monkeypatch.setattr(service_now, "PAGE_SIZE", 2)
    monkeypatch.setenv("SNOW_MAX_INCIDENTS", "2")
    pages, _ = snow
    pages += [
        FakeResponse(200, {"result": [incident("INC0010001"), incident("INC0010002")]}),
        FakeResponse(200, {"result": [incident("INC0010003")]}),
    ]
    with pytest.raises(service_now.ServiceNowDataError, match="More than 2"):
        service_now.get_active_incidents()


def test_endpoint_saves_to_confluence(snow, saved):
    pages, _ = snow
    pages.append(FakeResponse(200, {"result": [incident("INC0010002", "3 - Moderate"),
                                               incident("INC0010001", "1 - Critical")]}))

    r = TestClient(app).post("/shift/2026-12-16/Morning/sync/service-now")

    assert r.status_code == 200 and r.json() == {"ok": True, "count": 2}
    day, shift, rows = saved[0]
    assert (day, shift) == (date(2026, 12, 16), "Morning")
    assert [row["incident"] for row in rows] == ["INC0010002", "INC0010001"]


def test_bad_credentials_give_502_and_save_nothing(snow, saved):
    pages, _ = snow
    pages.append(FakeResponse(401, {"error": {}}))
    r = TestClient(app).post("/shift/2026-12-16/Night/sync/service-now")
    assert r.status_code == 502 and "credentials" in r.json()["detail"]
    assert saved == []


def test_invalid_incident_gives_502_not_500(snow, saved):
    pages, _ = snow
    pages.append(FakeResponse(200, {"result": [incident("BAD-1")]}))
    r = TestClient(app).post("/shift/2026-12-16/Night/sync/service-now")
    assert r.status_code == 502
    assert "row 1" in r.json()["detail"]
    assert saved == []


def test_missing_configuration_gives_503(monkeypatch, saved):
    monkeypatch.delenv("SNOW_INSTANCE", raising=False)
    r = TestClient(app).post("/shift/2026-12-16/Night/sync/service-now")
    assert r.status_code == 503


def test_unknown_shift_rejected(saved):
    r = TestClient(app).post("/shift/2026-12-16/Evening/sync/service-now")
    assert r.status_code == 422


def test_cli(snow, saved, capsys):
    pages, _ = snow
    pages.append(FakeResponse(200, {"result": [incident("INC0010001")]}))
    assert sync.main(["--shift", "Afternoon", "--date", "2026-12-16"]) == 0
    assert "Imported 1 incident into 2026-12-16 Afternoon" in capsys.readouterr().out
    assert saved[0][1] == "Afternoon"
