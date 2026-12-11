# migrate_columns.py
# Adds new columns to tables that already exist in the database.
# (Base.metadata.create_all only creates NEW tables - it never changes old ones.)
# Safe to run more than once. Run it before anything that reads the new columns.

from sqlalchemy import inspect, text

from databasefile import engine
import models  # creates any brand-new tables


# table -> [(column, SQL type)]

new_columns = {
    "venues": [("is_secret", "BOOLEAN"), ("password", "VARCHAR"), ("clue", "VARCHAR"),
               ("owner_code", "VARCHAR"), ("owner_updated_at", "TIMESTAMP")],
    "tables": [("seats", "INTEGER"), ("is_vip", "BOOLEAN"), ("price", "FLOAT")],
    "reservations": [("promo_code", "VARCHAR"), ("discount", "FLOAT"), ("bottles_total", "FLOAT"),
                     ("paid_at", "TIMESTAMP"), ("reminded", "BOOLEAN"), ("rating_asked", "BOOLEAN")],
    "sponsors": [("details", "VARCHAR"), ("promo_code", "VARCHAR"), ("discount_percent", "INTEGER")],
    "booking_sessions": [("sponsor_id", "INTEGER"), ("bottles", "VARCHAR"),
                         ("flash_venue_id", "INTEGER"), ("flash_type", "VARCHAR"),
                         ("language", "VARCHAR"), ("last_options", "VARCHAR")]
}

with engine.begin() as connection:

    for table_name in new_columns:

        existing = []
        for column in inspect(connection).get_columns(table_name):
            existing.append(column["name"])

        for column_name, sql_type in new_columns[table_name]:
            if column_name not in existing:
                connection.execute(text(
                    f"ALTER TABLE {table_name} ADD COLUMN {column_name} {sql_type}"
                ))
                print("Added column:", table_name + "." + column_name)

print("Columns ready")
