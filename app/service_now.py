import os
import re
from urllib.parse import urlparse

import requests

TIMEOUT_SECONDS = 20
PAGE_SIZE = 100
DEFAULT_QUERY = "active=true^ORDERBYpriority"
DEFAULT_MAX_INCIDENTS = 500
NO_CI = "Not specified"
UNASSIGNED = "Unassigned"
INCIDENT_FIELDS = ",".join(
    (
        "number",
        "priority",
        "state",
        "short_description",
        "description",
        "work_notes",
        "assigned_to",
        "cmdb_ci",
    )
)


class ServiceNowConfigurationError(Exception):
    pass


class ServiceNowAuthError(Exception):
    pass


class ServiceNowDataError(Exception):
    pass


def _configuration():
    instance = os.getenv("SNOW_INSTANCE", "").strip().rstrip("/")
    username = os.getenv("SNOW_USERNAME", "").strip()
    password = os.getenv("SNOW_PASSWORD", "")
    parsed_instance = urlparse(instance)

    if not instance or parsed_instance.scheme not in ("http", "https") or not parsed_instance.netloc:
        raise ServiceNowConfigurationError(
            "SNOW_INSTANCE must be an HTTP(S) ServiceNow instance URL"
        )
    if not username or not password:
        raise ServiceNowConfigurationError(
            "SNOW_USERNAME and SNOW_PASSWORD must be configured"
        )
    return instance, username, password


def _max_incidents():
    raw = os.getenv("SNOW_MAX_INCIDENTS", "").strip()
    if not raw:
        return DEFAULT_MAX_INCIDENTS
    if not raw.isdigit() or int(raw) < 1:
        raise ServiceNowConfigurationError("SNOW_MAX_INCIDENTS must be a positive whole number")
    return int(raw)


def _field(record, name, display=False):
    value = record.get(name, "")
    if isinstance(value, dict):
        value = value.get("display_value" if display else "value") or value.get(
            "value" if display else "display_value"
        )
    return str(value or "").strip()


def _priority(record):
    value = _field(record, "priority")
    match = re.match(r"\s*([1-5])(?:\D|$)", value)
    if not match:
        raise ServiceNowDataError(
            f"Incident {_field(record, 'number')} has an unsupported priority"
        )
    return {"1": "P1", "2": "P2", "3": "P3", "4": "P4", "5": "P4"}[match.group(1)]


def map_incident(record):
    description = _field(record, "short_description") or _field(record, "description")
    state = _field(record, "state", display=True)
    status = " - ".join(part for part in (state, description) if part)

    return {
        "priority": _priority(record),
        "incident": _field(record, "number"),
        "ci": _field(record, "cmdb_ci", display=True) or NO_CI,
        "status": status,
        "next_action": _field(record, "work_notes"),
        "assignee": _field(record, "assigned_to", display=True) or UNASSIGNED,
        "state": "open",
        "root_cause": "",
        "fix": "",
    }


def _get_page(session, url, query, offset):
    response = session.get(
        url,
        params={
            "sysparm_query": query,
            "sysparm_display_value": "all",
            "sysparm_exclude_reference_link": "true",
            "sysparm_fields": INCIDENT_FIELDS,
            "sysparm_limit": str(PAGE_SIZE),
            "sysparm_offset": str(offset),
        },
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code in (401, 403):
        raise ServiceNowAuthError(
            "ServiceNow rejected the configured credentials or they cannot read incidents"
        )
    response.raise_for_status()
    try:
        results = response.json().get("result")
    except ValueError:
        raise ServiceNowDataError("ServiceNow returned a response that is not JSON")
    if not isinstance(results, list):
        raise ServiceNowDataError("ServiceNow returned an invalid incident list")
    return results


def get_active_incidents():
    """Fetch every incident matching SNOW_QUERY, mapped to handover rows.

    Raises ServiceNowDataError instead of returning a partial list when more
    incidents match than SNOW_MAX_INCIDENTS allows, because an import replaces
    the shift's entries.
    """
    instance, username, password = _configuration()
    limit = _max_incidents()
    query = os.getenv("SNOW_QUERY", "").strip() or DEFAULT_QUERY
    url = f"{instance}/api/now/table/incident"

    records = []
    with requests.Session() as session:
        session.auth = (username, password)
        session.headers["Accept"] = "application/json"
        while True:
            page = _get_page(session, url, query, len(records))
            records.extend(page)
            if len(records) > limit:
                raise ServiceNowDataError(
                    f"More than {limit} incidents match SNOW_QUERY; narrow the query "
                    "or raise SNOW_MAX_INCIDENTS"
                )
            if len(page) < PAGE_SIZE:
                break
    return [map_incident(record) for record in records]
