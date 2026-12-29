import argparse

from ..db import engine, rows
from ..samples import DEMO_EMAIL

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", default=DEMO_EMAIL)
    args = parser.parse_args()
    with engine.connect() as c:
        runs = rows(
            c,
            "SELECT r.* FROM evaluation_runs r JOIN users u ON r.user_id=u.id WHERE u.email=:e ORDER BY r.id DESC",
            e=args.email,
        )
    for r in runs:
        m = r["metrics"]
        print(
            r["id"],
            r["mode"],
            r["strategy"],
            r["config"]["split"],
            m["cases"],
            "cases, accuracy",
            round(m["accuracy"], 3),
            "p95 ms",
            m["p95_ms"],
        )
