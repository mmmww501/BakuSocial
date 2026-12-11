# add_tables.py
# Gives every venue that has no tables a set of demo tables,
# so people can book a table at any venue. Safe to run more than once.

from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue, Table


# Demo table statuses for venues that don't have tables yet
demo_tables = {
    "Caspian Kitchen": ["Available", "Occupied", "Available", "Available", "Occupied", "Available"],
    "Velvet Bar": ["Occupied", "Occupied", "Available", "Occupied", "Available", "Occupied"]
}

with Session(engine) as session:

    for venue in session.query(Venue).all():

        has_tables = session.query(Table).filter(Table.venue_id == venue.id).count() > 0

        if has_tables:
            print("Already has tables:", venue.name)

        elif venue.name in demo_tables:

            number = 1
            for status in demo_tables[venue.name]:
                session.add(Table(venue_id=venue.id, table_number=number, status=status))
                number += 1

            print("Added", len(demo_tables[venue.name]), "tables:", venue.name)

    session.commit()

print("Tables ready!")
