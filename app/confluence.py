import os, html, requests

BASE = os.environ["CONF_URL"]
AUTH = (os.environ["CONF_EMAIL"], os.environ["CONF_TOKEN"])

def create_handover(ticket, summary, resolution, date):
    body = (
        f"<h2>ServiceNow Ticket</h2><p>{html.escape(ticket)}</p>"
        f"<h2>Summary</h2><p>{html.escape(summary)}</p>"
        f"<h2>Resolution</h2><p>{html.escape(resolution)}</p>"
    )
    payload = {
        "type": "page",
        "title": f"HO-{date}-{ticket}",
        "space": {"key": os.environ["CONF_SPACE"]},
        "ancestors": [{"id": os.environ["CONF_PARENT_ID"]}],
        "body": {"storage": {"value": body, "representation": "storage"}},
    }
    r = requests.post(f"{BASE}/rest/api/content", json=payload, auth=AUTH)
    print(r.status_code, r.text[:300])   # keep this while debugging
    r.raise_for_status()
    page_id = r.json()["id"]

    requests.post(f"{BASE}/rest/api/content/{page_id}/label",
                  json=[{"prefix": "global", "name": ticket.lower()}], auth=AUTH)
    return page_id

if __name__ == "__main__":
    print(create_handover("INC0012345", "DB connection timeouts", "Restarted pool, raised limit", "2026-11-28"))

def search_handovers(q=None, label=None, limit=10):
    clauses = [f'ancestor = {os.environ["CONF_PARENT_ID"]}', 'type = page']
    if label:
        clauses.append(f'label = "{label.lower()}"')
    if q:
        safe = q.replace('"', '\\"')
        clauses.append(f'text ~ "{safe}"')
    cql = " and ".join(clauses) + " order by created desc"

    r = requests.get(f"{BASE}/rest/api/content/search",
                     params={"cql": cql, "limit": limit}, auth=AUTH)
    r.raise_for_status()
    return [
        {"id": p["id"], "title": p["title"], "url": BASE + p["_links"]["webui"]}
        for p in r.json()["results"]
    ]


def get_handover(page_id):
    r = requests.get(f"{BASE}/rest/api/content/{page_id}",
                     params={"expand": "body.storage,metadata.labels"}, auth=AUTH)
    r.raise_for_status()
    return r.json()