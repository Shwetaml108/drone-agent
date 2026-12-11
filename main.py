
import json

from engine import load_config, Tracker, process_frame
from db import init_db, save, search


def run(scenario="scenario.json", db="agent.db"):
    cfg = load_config()
    tracker = Tracker()
    con = init_db(db)

    with open(scenario) as file:
        frames = json.load(file)

    for frame in frames:
        logs, alerts = process_frame(frame, tracker, cfg)
        save(con, frame, logs, alerts)

    con.commit()
    return con


if __name__ == "__main__":
    con = run()

    print("ALERTS:")

    for row in con.execute(
        "SELECT ts, severity, message FROM alerts"
    ):
        print(row)

    print("\nTRUCK EVENTS:")

    for row in search(con, obj="truck"):
        print(row)
