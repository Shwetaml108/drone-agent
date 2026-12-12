
def summary(con):
    first, last, n = con.execute(
        "SELECT MIN(ts), MAX(ts), COUNT(*) FROM frames"
    ).fetchone()

    labels = [
        r[0] for r in con.execute(
            "SELECT DISTINCT label FROM events ORDER BY label"
        )
    ]

    total = con.execute(
        "SELECT COUNT(*) FROM alerts"
    ).fetchone()[0]

    crit = con.execute(
        "SELECT COUNT(*) FROM alerts WHERE LOWER(severity)='critical'"
    ).fetchone()[0]

    top = con.execute(
        """SELECT message FROM alerts
           WHERE LOWER(severity)='critical'
           ORDER BY ts LIMIT 1"""
    ).fetchone()

    if not n:
        return "No drone frames are available."

    result = (
        f"From {first[11:16]} to {last[11:16]}, "
        f"the drone captured {n} frames showing "
        f"{', '.join(labels)}; the agent raised "
        f"{total} alerts ({crit} critical)"
    )

    return result + (
    f", the first being: {top[0].rstrip('.')}" if top else ""
) + "."


def answer(con, question):
    q = question.lower()

    if "summar" in q:
        return summary(con)

    if "loiter" in q:
        rows = con.execute(
            """SELECT message FROM alerts
               WHERE rule='loitering' ORDER BY ts"""
        ).fetchall()

        return " ".join(r[0] for r in rows) or "No loitering was detected."

    if "alert" in q:
        sev = next(
            (s for s in ("critical", "warning", "info") if s in q),
            None
        )

        sql = "SELECT ts, severity, message FROM alerts"
        args = ()

        if sev:
            sql += " WHERE LOWER(severity)=?"
            args = (sev,)

        rows = con.execute(sql + " ORDER BY ts", args).fetchall()

        return "\n".join(
            f"{r[0][11:16]} [{r[1]}] {r[2]}" for r in rows
        ) or "No alerts found."

    if "battery" in q:
        r = con.execute(
            "SELECT MIN(battery), MAX(battery) FROM frames"
        ).fetchone()

        return (
            f"Drone battery went from {r[1]:.0f}% "
            f"down to {r[0]:.0f}% during this video."
        )

    if "object" in q or ("what" in q and "video" in q):
        rows = con.execute(
            """SELECT label, obj_type, COUNT(*)
               FROM events GROUP BY label, obj_type ORDER BY label"""
        ).fetchall()

        if not rows:
            return "No objects were detected."

        return "Objects seen: " + "; ".join(
            f"{label} ({obj_type}, {count} sightings)"
            for label, obj_type, count in rows
        ) + "."

    types = [
        r[0] for r in con.execute(
            "SELECT DISTINCT obj_type FROM events"
        )
    ]

    for t in types:
        if t.lower() in q:
            rows = con.execute(
                """SELECT ts, zone, label FROM events
                   WHERE obj_type=? ORDER BY ts""",
                (t,)
            ).fetchall()

            return f"{len(rows)} {t} event(s): " + "; ".join(
                f"{label} at {zone}, {ts[11:16]}"
                for ts, zone, label in rows
            ) + "."

    return (
        "I can answer questions about objects, alerts, "
        "loitering, battery, or specific types like truck or person. "
        "Try 'Give me a summary'."
    )
