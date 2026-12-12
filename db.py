
import sqlite3


def init_db(path="agent.db"):
    con = sqlite3.connect(path)

    con.executescript("""
    DROP TABLE IF EXISTS frames;
    DROP TABLE IF EXISTS events;
    DROP TABLE IF EXISTS alerts;

    CREATE TABLE frames(
        id INTEGER PRIMARY KEY,
        ts TEXT,
        zone TEXT,
        description TEXT,
        altitude REAL,
        battery REAL
    );

    CREATE TABLE events(
        id INTEGER PRIMARY KEY,
        frame_id INTEGER,
        ts TEXT,
        zone TEXT,
        obj_type TEXT,
        label TEXT,
        message TEXT
    );

    CREATE TABLE alerts(
        id INTEGER PRIMARY KEY,
        frame_id INTEGER,
        ts TEXT,
        severity TEXT,
        rule TEXT,
        message TEXT
    );

    CREATE INDEX idx_frames_ts ON frames(ts);
    CREATE INDEX idx_events_type ON events(obj_type);
    """)

    return con


def save(con, frame, logs, alerts):
    desc = (", ".join(o["label"] for o in frame["objects"]) or "no objects") + f" at {frame['zone']}"

    cur = con.execute(
        """INSERT INTO frames
        (ts, zone, description, altitude, battery)
        VALUES (?, ?, ?, ?, ?)""",
        (
            frame["ts"],
            frame["zone"],
            desc,
            frame["telemetry"]["alt"],
            frame["telemetry"]["battery"]
        )
    )

    fid = cur.lastrowid

    for log in logs:
        con.execute(
            """INSERT INTO events
            (frame_id, ts, zone, obj_type, label, message)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                fid,
                frame["ts"],
                frame["zone"],
                log["type"],
                log["label"],
                log["message"]
            )
        )

    for severity, rule, message in alerts:
        con.execute(
            """INSERT INTO alerts
            (frame_id, ts, severity, rule, message)
            VALUES (?, ?, ?, ?, ?)""",
            (
                fid,
                frame["ts"],
                severity,
                rule,
                message
            )
        )


def search(con, obj=None, start=None, end=None):
    query = "SELECT ts, zone, label, message FROM events WHERE 1=1"
    args = []

    if obj:
        query += " AND (obj_type LIKE ? OR label LIKE ?)"
        args += [f"%{obj}%"] * 2

    if start:
        query += " AND ts >= ?"
        args.append(start)

    if end:
        query += " AND ts <= ?"
        args.append(end)

    return con.execute(
        query + " ORDER BY ts",
        args
    ).fetchall()
