# add_contacts.py
# Adds the phone and booking_url columns to the existing venues table
# (create_all in models.py only creates NEW tables, it never changes old ones)
# and fills them with demo contact details. Safe to run more than once.

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue


# Demo contact details - fictional numbers and example.com links

contacts = {
    "Midnight Lounge": {
        "phone": "+994 50 000 00 01",
        "booking_url": "https://example.com/book/midnight-lounge"
    },
    "Caspian Kitchen": {
        "phone": "+994 50 000 00 02",
        "booking_url": "https://example.com/book/caspian-kitchen"
    },
    "Velvet Bar": {
        "phone": "+994 50 000 00 03",
        "booking_url": "https://example.com/book/velvet-bar"
    }
}


# 1. Add the new columns if they are missing

existing_columns = []

for column in inspect(engine).get_columns("venues"):
    existing_columns.append(column["name"])

with engine.begin() as connection:

    for new_column in ["phone", "booking_url"]:

        if new_column not in existing_columns:
            connection.execute(
                text(f"ALTER TABLE venues ADD COLUMN {new_column} VARCHAR")
            )
            print("Added column:", new_column)

        else:
            print("Column already exists:", new_column)


# 2. Fill in the demo contact details

with Session(engine) as session:

    for venue in session.query(Venue).all():

        if venue.name in contacts:
            venue.phone = contacts[venue.name]["phone"]
            venue.booking_url = contacts[venue.name]["booking_url"]
            print("Updated:", venue.name)

    session.commit()

print("Contact details ready!")
