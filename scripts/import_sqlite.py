"""One-time import into an empty, initialized PostgreSQL deployment."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from app import db


def transfer(path):
    if not db.DATABASE_URL:
        raise RuntimeError("Set DATABASE_URL for the destination")
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as src:
        src.row_factory = sqlite3.Row
        src.execute("BEGIN")
        with db.get_conn() as dst:
            dst.execute("LOCK TABLE leads, messages, deliveries, slots IN ACCESS EXCLUSIVE MODE")
            for table in ("leads", "messages", "deliveries"):
                if dst.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                    raise RuntimeError("Destination must contain no customer records")
            for slot in src.execute("SELECT * FROM slots"):
                dst.execute(
                    "INSERT INTO slots VALUES (?, ?, ?) ON CONFLICT(slot_id) DO UPDATE "
                    "SET booked=greatest(slots.booked, excluded.booked)",
                    tuple(slot),
                )
            for table in ("leads", "messages", "deliveries"):
                columns = [col.name for col in dst.execute(f"SELECT * FROM {table} LIMIT 0").description]
                placeholders = ", ".join("?" for _ in columns)
                for row in src.execute(f"SELECT * FROM {table}"):
                    dst.execute(f"INSERT INTO {table} VALUES ({placeholders})",
                                tuple(row[col] for col in columns))
            dst.execute("SELECT setval(pg_get_serial_sequence('messages','id'), "
                        "COALESCE(MAX(id),0)+1, false) FROM messages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    transfer(parser.parse_args().source)
