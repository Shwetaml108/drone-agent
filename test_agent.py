
from engine import Tracker, process_frame, load_config
from main import run
from db import search
from qa import answer, summary

cfg = load_config()


def frame(ts, zone, objs, battery=90, alt=30):
    return {
        "ts": ts,
        "zone": zone,
        "objects": objs,
        "telemetry": {
            "alt": alt,
            "battery": battery
        }
    }


PERSON = {"type": "person", "label": "person"}
TRUCK = {"type": "truck", "label": "blue Ford F150"}
SMOKE = {"type": "smoke", "label": "smoke"}


def test_truck_logged_correctly():
    logs, _ = process_frame(
        frame("2026-12-10T12:00:00", "garage", [TRUCK]),
        Tracker(),
        cfg
    )

    assert logs[0]["message"] == "Blue Ford F150 spotted at garage, 12:00."


def test_loitering_alert_across_midnight():
    tracker = Tracker()
    rules = []

    for ts in [
        "2026-12-10T23:50:00",
        "2026-12-10T23:55:00",
        "2026-12-11T00:01:00"
    ]:
        alerts = process_frame(
            frame(ts, "main_gate", [PERSON]),
            tracker,
            cfg
        )[1]

        rules += [alert[1] for alert in alerts]

    assert "loitering" in rules


def test_no_alert_for_person_at_noon():
    _, alerts = process_frame(
        frame("2026-12-10T12:00:00", "main_gate", [PERSON]),
        Tracker(),
        cfg
    )

    assert alerts == []


def test_repeat_vehicle():
    tracker = Tracker()

    process_frame(
        frame("2026-12-10T12:00:00", "garage", [TRUCK]),
        tracker,
        cfg
    )

    _, alerts = process_frame(
        frame("2026-12-10T15:30:00", "main_gate", [TRUCK]),
        tracker,
        cfg
    )

    assert any(alert[1] == "repeat_vehicle" for alert in alerts)


def test_continuous_presence_is_not_a_repeat_visit():
    tracker = Tracker()
    car = {"type": "car", "label": "vehicle_1"}

    for ts, zone in [
        ("2026-12-12T10:00:00", "driveway"),
        ("2026-12-12T10:01:00", "garage"),
        ("2026-12-12T10:02:00", "garage")
    ]:
        _, alerts = process_frame(
            frame(ts, zone, [car]),
            tracker,
            cfg
        )

        assert not any(
            alert[1] == "repeat_vehicle"
            for alert in alerts
        )


def test_low_battery_and_altitude():
    _, alerts = process_frame(
        frame(
            "2026-12-10T12:00:00",
            "garage",
            [],
            battery=10,
            alt=60
        ),
        Tracker(),
        cfg
    )

    assert {"low_battery", "altitude"} <= {
        alert[1] for alert in alerts
    }


def test_search_by_object():
    con = run(db=":memory:")

    assert len(search(con, obj="truck")) == 2


def test_summary_mentions_alert_count():
    con = run(db=":memory:")
    try:
        result = summary(con)
        assert "9 alerts" in result
    finally:
        con.close()


def test_qa_lists_objects():
    con = run(db=":memory:")
    try:
        result = answer(con, "What objects were in the video?")
        assert "blue ford f150" in result.lower()
    finally:
        con.close()


def test_smoke_raises_critical_hazard():
    _, alerts = process_frame(
        frame("2026-12-10T14:10:00", "warehouse", [SMOKE]),
        Tracker(),
        cfg
    )

    assert any(
        alert[0] == "critical" and alert[1] == "hazard"
        for alert in alerts
    )


def test_hazard_alert_not_repeated_while_continuing():
    tracker = Tracker()

    process_frame(
        frame("2026-12-10T14:10:00", "warehouse", [SMOKE]),
        tracker,
        cfg
    )

    _, alerts = process_frame(
        frame("2026-12-10T14:15:00", "warehouse", [SMOKE]),
        tracker,
        cfg
    )

    assert not any(alert[1] == "hazard" for alert in alerts)


def test_vehicle_at_night_warns():
    van = {"type": "truck", "label": "black van"}

    _, alerts = process_frame(
        frame("2026-12-11T02:10:00", "garage", [van]),
        Tracker(),
        cfg
    )

    assert any(alert[1] == "night_vehicle" for alert in alerts)


def test_every_alert_rule_has_a_recommendation():
    rules = [
        "loitering",
        "restricted_zone",
        "night_activity",
        "night_vehicle",
        "repeat_vehicle",
        "hazard",
        "low_battery",
        "altitude"
    ]

    for rule in rules:
        assert cfg["recommendations"][rule]


def test_real_video_pipeline_runs():
    con = run(
        scenario="real_video.json",
        db=":memory:"
    )

    try:
        stats = con.execute("""
            SELECT
                (SELECT COUNT(*) FROM frames),
                (SELECT COUNT(*) FROM events),
                (SELECT COUNT(*) FROM alerts)
        """).fetchone()

        assert stats[0] == 5
        assert stats[1] == 8
        assert stats[2] == 0
    finally:
        con.close()
