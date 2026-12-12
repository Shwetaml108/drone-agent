
import json
from datetime import datetime


def cap(s):
    return s[:1].upper() + s[1:]


def load_config(path="config.json"):
    with open(path) as f:
        return json.load(f)


def is_night(ts, cfg):
    return ts.hour >= cfg["night_start"] or ts.hour < cfg["night_end"]


class Tracker:
    """The agent's memory across frames."""

    def __init__(self):
        self.active = {}
        self.visits = {}
        self.alerted = set()
        self.drone_done = set()
        self.last_ts = None
        self.prev_labels = set()

    def update(self, ts, zone, labels, gap_limit):
        # A long silence between frames breaks continuous tracking.
        if self.last_ts and (ts - self.last_ts).total_seconds() / 60 > gap_limit:
            self.active = {}
            self.prev_labels = set()

        self.last_ts = ts

        # Count a new visit only when an object reappears
        # after being absent from the previous frame.
        now = set(labels)

        for label in now - self.prev_labels:
            self.visits[label] = self.visits.get(label, 0) + 1

        self.prev_labels = now

        current = {(label, zone) for label in labels}

        self.active = {
            key: value for key, value in self.active.items()
            if key in current
        }

        self.alerted = {
            alert for alert in self.alerted
            if alert[1] in current
        }

        for key in current:
            if key not in self.active:
                self.active[key] = ts

    def dwell(self, key, ts):
        return (ts - self.active[key]).total_seconds() / 60

    def first_time(self, rule, key):
        # Prevents repeating the same alert every frame.
        if (rule, key) in self.alerted:
            return False

        self.alerted.add((rule, key))
        return True

    def drone_once(self, name):
        if name in self.drone_done:
            return False

        self.drone_done.add(name)
        return True


def process_frame(frame, tracker, cfg):
    ts = datetime.fromisoformat(frame["ts"])
    zone = frame["zone"]
    objs = frame["objects"]
    tel = frame["telemetry"]

    tracker.update(
        ts,
        zone,
        [o["label"] for o in objs],
        cfg["max_gap_minutes"]
    )

    t = f"{ts:%H:%M}"
    night = is_night(ts, cfg)

    logs = []
    alerts = []

    for o in objs:
        key = (o["label"], zone)

        logs.append({
            "type": o["type"],
            "label": o["label"],
            "message": f"{cap(o['label'])} spotted at {zone}, {t}."
        })

        if o["type"] == "person":
            if zone in cfg["restricted_zones"] and tracker.first_time("restricted", key):
                alerts.append((
                    "critical",
                    "restricted_zone",
                    f"Person in restricted zone {zone}, {t}."
                ))

            if night and tracker.first_time("night", key):
                alerts.append((
                    "warning",
                    "night_activity",
                    f"Person detected at {zone} at night, {t}."
                ))

            if night and tracker.dwell(key, ts) >= cfg["loiter_minutes"] and tracker.first_time("loiter", key):
                alerts.append((
                    "critical",
                    "loitering",
                    f"Person loitering at {zone}, {t}."
                ))

        elif o["type"] in cfg.get("hazards", []):
            if tracker.first_time("hazard", key):
                alerts.append((
                    "critical",
                    "hazard",
                    f"{cap(o['label'])} detected at {zone}, {t}."
                ))

        elif o["type"] in ("car", "truck", "van"):
            if night and tracker.first_time("night_vehicle", key):
                alerts.append((
                    "warning",
                    "night_vehicle",
                    f"{cap(o['label'])} at {zone} at night, {t}."
                ))

            if tracker.visits.get(o["label"], 0) >= 2 and tracker.first_time("repeat", key):
                alerts.append((
                    "info",
                    "repeat_vehicle",
                    f"{cap(o['label'])} entered {tracker.visits[o['label']]} times today, latest at {zone}, {t}."
                ))

    if tel["battery"] < cfg["min_battery"] and tracker.drone_once("battery"):
        alerts.append((
            "critical",
            "low_battery",
            f"Drone battery low ({tel['battery']}%), {t}."
        ))

    if tel["alt"] > cfg["max_altitude"] and tracker.drone_once("altitude"):
        alerts.append((
            "warning",
            "altitude",
            f"Drone above allowed altitude ({tel['alt']} m), {t}."
        ))

    return logs, alerts
