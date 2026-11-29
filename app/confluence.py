import os, re, html, requests

BASE = os.environ["CONF_URL"]
AUTH = (os.environ["CONF_EMAIL"], os.environ["CONF_TOKEN"])
SPACE = os.environ["CONF_SPACE"]
PARENT = os.environ["CONF_PARENT_ID"]


def _label(s):
    return re.sub(r"[^a-z0-9_-]", "-", s.lower()).strip("-")


def _plain(storage_html, n=300):
    text = re.sub(r"<[^>]+>", " ", storage_html)
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return text[:n]


def create_handover(d):
    def e(k):
        return html.escape(d.get(k) or "").replace("\n", "<br/>")

    body = (
        f"<p><strong>Shift:</strong> {e('shift')} | "
        f"<strong>Application:</strong> {e('application')} | "
        f"<strong>Severity:</strong> {e('severity')} | "
        f"<strong>Status:</strong> {e('status')}</p>"
        f"<h2>ServiceNow Ticket</h2><p>{e('ticket')}</p>"
        f"<h2>Summary</h2><p>{e('summary')}</p>"
        f"<h2>Resolution</h2><p>{e('resolution')}</p>"
        f"<h2>Pending Items</h2><p>{e('pending')}</p>"
    )
    payload = {
        "type": "page",
        "title": f"HO-{d['date']}-{d['ticket']}",
        "space": {"key": SPACE},
        "ancestors": [{"id": PARENT}],
        "body": {"storage": {"value": body, "representation": "storage"}},
    }
    r = requests.post(f"{BASE}/rest/api/content", json=payload, auth=AUTH)
    r.raise_for_status()
    page_id = r.json()["id"]

    names = {d["ticket"], d.get("application"), d.get("severity"), d.get("status")}
    labels = [{"prefix": "global", "name": _label(n)} for n in names if n]
    requests.post(f"{BASE}/rest/api/content/{page_id}/label", json=labels, auth=AUTH)
    return page_id


def search_handovers(q=None, label=None, limit=10):
    clauses = [f"ancestor = {PARENT}", "type = page"]
    if label:
        clauses.append(f'label = "{_label(label)}"')
    if q:
        safe = q.replace("\\", "\\\\").replace('"', '\\"')
        clauses.append(f'text ~ "{safe}"')
    cql = " and ".join(clauses) + " order by created desc"

    r = requests.get(
        f"{BASE}/rest/api/content/search",
        params={"cql": cql, "limit": limit, "expand": "body.storage"},
        auth=AUTH,
    )
    r.raise_for_status()
    return [
        {
            "id": p["id"],
            "title": p["title"],
            "url": BASE + p["_links"]["webui"],
            "preview": _plain(p["body"]["storage"]["value"]),
        }
        for p in r.json()["results"]
    ]


def get_handover(page_id):
    r = requests.get(
        f"{BASE}/rest/api/content/{page_id}",
        params={"expand": "body.storage,metadata.labels"},
        auth=AUTH,
    )
    r.raise_for_status()
    return r.json()