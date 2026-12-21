from sqlalchemy import inspect, text
from .extensions import db

NEW_COLS = {"farmer_profiles": {
    "mobile_number": "VARCHAR(20)", "latitude": "FLOAT", "longitude": "FLOAT",
    "location_note": "VARCHAR(160)", "alerts_enabled": "BOOLEAN NOT NULL DEFAULT 1",
    "push_topic": "VARCHAR(60)"}}


def ensure_columns():
    """Add new columns to tables created by an older version (create_all never alters tables)."""
    insp = inspect(db.engine)
    for table, cols in NEW_COLS.items():
        if not insp.has_table(table):
            continue
        have = {c["name"] for c in insp.get_columns(table)}
        for name, ddl in cols.items():
            if name not in have:
                db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
    db.session.commit()
