import os, requests

# Sample tickets in the same shape ServiceNow's Table API returns (display values on)
MOCK_TICKETS = [
    {"number": "INC0010101", "priority": "1 - Critical",
     "short_description": "Members unable to log in to the portal, authentication timeouts",
     "cmdb_ci": "Member Portal", "assigned_to": "Soma"},
    {"number": "INC0010102", "priority": "2 - High",
     "short_description": "Claims API response time above 5 seconds",
     "cmdb_ci": "Claims API", "assigned_to": "Ravi Kumar"},
    {"number": "INC0010103", "priority": "3 - Moderate",
     "short_description": "Disk usage at 88 percent on reporting server",
     "cmdb_ci": "Reporting DB", "assigned_to": "Anita Rao"},
    {"number": "INC0010104", "priority": "3 - Moderate",
     "short_description": "Nightly batch job finished late, downstream feeds delayed",
     "cmdb_ci": "Batch Scheduler", "assigned_to": "Soma"},
    {"number": "INC0010105", "priority": "4 - Low",
     "short_description": "Grafana dashboard panel showing no data after upgrade",
     "cmdb_ci": "Grafana", "assigned_to": "Ravi Kumar"},
]


def _cfg():
    try:
        url = os.environ["SN_URL"].strip().rstrip("/")
        user = os.environ["SN_USER"].strip()
        pw = os.environ["SN_PASS"].strip()
    except KeyError:
        raise RuntimeError("ServiceNow settings (SN_URL, SN_USER, SN_PASS) are not set")
    return url, (user, pw)


def _priority(p):
    n = (p or "3")[:1]
    return {"1": "P1", "2": "P2", "3": "P3"}.get(n, "P4")


def _s(v):
    return v if isinstance(v, str) else ""


def _fetch(limit):
    if os.environ.get("SN_MOCK") == "1":
        return MOCK_TICKETS

    url, auth = _cfg()
    query = "active=true"
    group = os.environ.get("SN_GROUP", "").strip()
    if group:
        query += f"^assignment_group.name={group}"
    query += "^ORDERBYpriority"

    r = requests.get(
        f"{url}/api/now/table/incident",
        params={
            "sysparm_query": query,
            "sysparm_fields": "number,priority,short_description,cmdb_ci,assigned_to",
            "sysparm_display_value": "true",
            "sysparm_limit": limit,
        },
        headers={"Accept": "application/json"},
        auth=auth,
        timeout=20,
    )
    r.raise_for_status()
    try:
        return r.json()["result"]
    except (ValueError, KeyError):
        raise RuntimeError("ServiceNow did not return JSON. The instance may be hibernating")


def pull_incidents(limit=100):
    return [
        {
            "priority": _priority(_s(t.get("priority"))),
            "incident": _s(t.get("number")).upper(),
            "ci": _s(t.get("cmdb_ci")),
            "status": _s(t.get("short_description")),
            "next_action": "",
            "assignee": _s(t.get("assigned_to")),
            "state": "open",
            "root_cause": "",
            "fix": "",
        }
        for t in _fetch(limit)
    ]