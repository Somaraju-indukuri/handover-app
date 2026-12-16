# Shift Handover

A FastAPI app for managing shift handovers in Confluence. It also supports an
on-demand import of active incidents from ServiceNow.

## Configuration

Set these environment variables before starting the app:

| Variable | Purpose |
| --- | --- |
| `CONF_URL` | Confluence API base URL, such as `https://company.atlassian.net/wiki` |
| `CONF_EMAIL` | Confluence account email |
| `CONF_TOKEN` | Confluence API token |
| `CONF_SPACE` | Confluence space key |
| `CONF_PARENT_ID` | ID of the parent page under which handovers are stored |
| `SNOW_INSTANCE` | ServiceNow instance URL, such as `https://company.service-now.com` |
| `SNOW_USERNAME` | ServiceNow integration account username |
| `SNOW_PASSWORD` | ServiceNow integration account password |
| `SNOW_QUERY` | Optional ServiceNow encoded query; defaults to `active=true^ORDERBYpriority` |
| `SNOW_MAX_INCIDENTS` | Optional cap on incidents per import; defaults to `500` |

Use test-instance credentials with the minimum permissions needed to read the
Incident table. Keep credentials out of source control and logs.

For example, in PowerShell:

```powershell
$env:CONF_URL = "https://company.atlassian.net/wiki"
$env:CONF_EMAIL = "user@example.com"
$env:CONF_TOKEN = "<Confluence API token>"
$env:CONF_SPACE = "OPS"
$env:CONF_PARENT_ID = "123456"
$env:SNOW_INSTANCE = "https://company.service-now.com"
$env:SNOW_USERNAME = "<ServiceNow integration username>"
$env:SNOW_PASSWORD = "<ServiceNow integration password>"
uvicorn app.main:app --reload
```

Install dependencies first with `pip install -r requirements.txt`.

## Importing ServiceNow incidents

Choose a date and shift, then select **Import from ServiceNow**. The app reads
every incident matching `SNOW_QUERY`, page by page. It maps each incident's
priority, state, configuration item, assignee, description, and work notes,
validates the result, and saves it to that date's Confluence handover page
under `CONF_PARENT_ID`. Incidents with no configuration item are shown as
"Not specified" and unassigned incidents as "Unassigned".

Import replaces the selected shift's existing entries; the UI asks for
confirmation first. Nothing is written to Confluence unless the whole import
succeeds: if any incident cannot be validated, or more than
`SNOW_MAX_INCIDENTS` match the query, the import stops with an error instead of
saving a partial list.

The equivalent endpoint is
`POST /shift/{YYYY-MM-DD}/{Morning|Afternoon|Night}/sync/service-now`.
ServiceNow and Confluence credentials are read from the server environment and
are never sent by the browser.

| Status | Meaning |
| --- | --- |
| `200` | Imported; the body gives the incident `count` |
| `409` | Someone else saved the page at the same time; retry |
| `422` | Bad date or shift name |
| `502` | ServiceNow rejected the credentials, returned data that could not be imported, or Confluence failed |
| `503` | ServiceNow settings are missing or invalid |

### Running an import without the UI

The same import can be run from the command line, for example from Windows
Task Scheduler or cron at each shift change. It uses the same environment
variables:

```powershell
python -m app.sync --shift Morning                     # today
python -m app.sync --shift Night --date 2026-12-16
```

It exits with status 0 on success and 1 on any error, with the reason printed
to stderr.

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest tests
```

The tests mock ServiceNow and Confluence, so they need no credentials.