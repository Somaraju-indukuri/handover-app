from datetime import date, timedelta
from app.confluence import save_shift


def o(p, inc, ci, status, nxt, who):
    return {"priority": p, "incident": inc, "ci": ci, "status": status, "next_action": nxt,
            "assignee": who, "state": "open", "root_cause": "", "fix": ""}


def done(p, inc, ci, status, who, cause, fix):
    return {"priority": p, "incident": inc, "ci": ci, "status": status, "next_action": "",
            "assignee": who, "state": "resolved", "root_cause": cause, "fix": fix}


SOMA, RAVI, ANITA = "Soma", "Ravi Kumar", "Anita Rao"

# offset = days before today -> (Morning, Afternoon, Night)
DAYS = {
    6: (
        [o("P2", "INC0020001", "Claims API", "Response time above 5 seconds", "Check connection pool metrics in Grafana", RAVI),
         o("P3", "INC0020002", "Reporting DB", "Disk usage at 88 percent", "Clean old export files", ANITA)],
        [done("P2", "INC0020001", "Claims API", "Response times back to normal", RAVI,
              "Connection pool exhausted after a traffic spike",
              "Restarted the API service and raised max pool size from 50 to 100"),
         o("P3", "INC0020002", "Reporting DB", "Disk usage at 88 percent", "Archive exports older than 30 days", ANITA)],
        [done("P3", "INC0020002", "Reporting DB", "Disk usage back to 60 percent", ANITA,
              "Old export files were never cleaned up",
              "Archived exports older than 30 days and added a weekly cleanup job")],
    ),
    5: (
        [o("P1", "INC0020003", "Member Portal", "Members unable to log in, authentication timeouts",
           "Check identity provider health and engage the platform team", SOMA)],
        [o("P1", "INC0020003", "Member Portal", "Platform team confirms certificate issue on the auth service, fix in progress",
           "Verify login after certificate renewal", SOMA)],
        [done("P1", "INC0020003", "Member Portal", "Login working for all members", SOMA,
              "Expired TLS certificate on the authentication service",
              "Renewed the certificate, restarted the auth pods and added an expiry alert 30 days ahead"),
         o("P4", "INC0020004", "Grafana", "Dashboard panel showing no data after upgrade",
           "Check the data source query after the upgrade", RAVI)],
    ),
    4: (
        [o("P4", "INC0020004", "Grafana", "Dashboard panel showing no data after upgrade",
           "Check the data source query after the upgrade", RAVI),
         o("P3", "INC0020005", "Batch Scheduler", "Nightly job finished 2 hours late",
           "Review job logs for the slow step", ANITA)],
        [done("P4", "INC0020004", "Grafana", "Panels showing data again", RAVI,
              "Data source name changed during the upgrade",
              "Updated the panel queries to the new data source name"),
         o("P3", "INC0020005", "Batch Scheduler", "Slow step identified: large table scan on an unindexed column",
           "Add the index in test and measure", ANITA)],
        [o("P3", "INC0020005", "Batch Scheduler", "Index added in test, runtime down from 2 hours to 15 minutes",
           "Raise a change request for production", ANITA)],
    ),
    3: (
        [o("P3", "INC0020005", "Batch Scheduler", "Change request approved for tonight",
           "Apply the index in production", ANITA),
         o("P2", "INC0020006", "Claims API", "Timeouts on claim submission again",
           "Check the connection pool first, same pattern as INC0020001", RAVI)],
        [done("P2", "INC0020006", "Claims API", "Submissions working again", RAVI,
              "Connection pool exhausted again, the pool size change was lost after a redeploy",
              "Restarted the API service and moved the pool setting into the config repo so redeploys keep it"),
         o("P3", "INC0020005", "Batch Scheduler", "Change request approved for tonight",
           "Apply the index in production", ANITA)],
        [done("P3", "INC0020005", "Batch Scheduler", "Nightly job finished on time", ANITA,
              "Full table scan on an unindexed column",
              "Applied the index in production through the approved change request")],
    ),
    2: (
        [o("P3", "INC0020007", "Reporting DB", "Disk usage at 85 percent again",
           "Check whether the weekly cleanup job ran", ANITA)],
        [done("P3", "INC0020007", "Reporting DB", "Disk usage back to 55 percent", ANITA,
              "Weekly cleanup job failed silently after a path change",
              "Corrected the path in the job and added a failure alert")],
        [],
    ),
    1: (
        [o("P1", "INC0020008", "Member Portal", "Intermittent 503 errors on the login page",
           "Check load balancer health and recent deploys", SOMA)],
        [o("P1", "INC0020008", "Member Portal", "Rolled back the last deploy, errors reduced but some 503s remain",
           "Check autoscaling limits", SOMA),
         o("P2", "INC0020009", "Claims API", "Slow responses on the search endpoint",
           "Check query times and the connection pool", RAVI)],
        [o("P1", "INC0020008", "Member Portal", "Autoscaling maximum too low during the evening peak",
           "Raise the limit in the morning after approval", SOMA),
         o("P2", "INC0020009", "Claims API", "Slow search queries, pool is healthy this time",
           "Review the slow query log", RAVI)],
    ),
}

if __name__ == "__main__":
    today = date.today()
    for offset, shifts in DAYS.items():
        day = today - timedelta(days=offset)
        for name, rows in zip(("Morning", "Afternoon", "Night"), shifts):
            if rows:
                save_shift(day, name, rows)
                print("saved", day, name, len(rows), "rows")
    print("done")