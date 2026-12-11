
# seed_data.py
# Puts our demo venues, tables, events and sponsors into PostgreSQL.
# Run it once. If venues are already in the database, it adds nothing.

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue, Table, Event, Sponsor


# Demo data (same as main.py - all simulated)

venues = [
    {
        "name": "Midnight Lounge",
        "category": "Club",
        "location": "Port Baku",
        "capacity": 200,
        "current_guests": 150,
        "female": 90,
        "male": 60,
        "table_price": 300,
        "tables": [
            {"id": 1, "status": "Occupied"},
            {"id": 2, "status": "Available"},
            {"id": 3, "status": "Occupied"},
            {
                "id": 4,
                "status": "Reserved",
                "expires_at": datetime.now() + timedelta(minutes=31)
            },
            {"id": 5, "status": "Available"},
            {"id": 6, "status": "Occupied"},
            {"id": 7, "status": "Available"},
            {"id": 8, "status": "Occupied"}
        ]
    },
    {
        "name": "Caspian Kitchen",
        "category": "Restaurant",
        "location": "White City",
        "capacity": 100,
        "current_guests": 40,
        "female": 20,
        "male": 20,
        "table_price": 100
    },
    {
        "name": "Velvet Bar",
        "category": "Bar",
        "location": "Fountain Square",
        "capacity": 80,
        "current_guests": 60,
        "female": 25,
        "male": 35,
        "table_price": 150
    }
]

events = [
    {
        "name": "Midnight House Party",
        "venue": "Midnight Lounge",
        "date": "2026-12-12",
        "time": "23:00",
        "music": "Deep House",
        "entry_fee": 30,
        "dress_code": "Smart Casual",
        "entry_requirement": "18+"
    },
    {
        "name": "Bring Your Own Bottle Night",
        "venue": "Velvet Bar",
        "date": "2026-12-19",
        "time": "21:00",
        "music": "Jazz and House",
        "entry_fee": 0,
        "dress_code": "Casual",
        "entry_requirement": "18+ and bring a bottle"
    },
    {
        "name": "Christmas Dinner",
        "venue": "Caspian Kitchen",
        "date": "2026-12-25",
        "time": "19:00",
        "music": "Live Jazz",
        "entry_fee": 80,
        "dress_code": "Elegant",
        "entry_requirement": "Reservation required"
    }
]

sponsors = [
    {
        "venue": "Velvet Bar",
        "campaign": "Weekend Special",
        "offer": "20% off selected food items",
        "valid_until": "2026-12-31"
    },
    {
        "venue": "Caspian Kitchen",
        "campaign": "Dinner for Friends",
        "offer": "Complimentary dessert for groups of 6 or more",
        "valid_until": "2026-12-25"
    },
    {
        "venue": "Midnight Lounge",
        "campaign": "VIP Experience",
        "offer": "15% off VIP table bookings",
        "valid_until": "2026-12-30"
    }
]


# Insert everything

with Session(engine) as session:

    # Stop if we already seeded, so we don't get duplicates
    if session.query(Venue.id).count() > 0:

        print("Venues already in the database - nothing added.")

    else:

        # Remembers each venue's database id, e.g. {"Velvet Bar": 3}
        venue_ids = {}

        for venue in venues:

            new_venue = Venue(
                name=venue["name"],
                category=venue["category"],
                location=venue["location"],
                capacity=venue["capacity"],
                current_guests=venue["current_guests"],
                female=venue["female"],
                male=venue["male"],
                table_price=venue["table_price"]
            )

            session.add(new_venue)
            session.flush()  # sends it to the database so it gets an id

            venue_ids[venue["name"]] = new_venue.id

            # Only some venues have tables
            for table in venue.get("tables", []):

                session.add(Table(
                    venue_id=new_venue.id,
                    table_number=table["id"],
                    status=table["status"],
                    expires_at=table.get("expires_at")
                ))

        for event in events:

            session.add(Event(
                venue_id=venue_ids[event["venue"]],
                name=event["name"],
                date=event["date"],
                time=event["time"],
                music=event["music"],
                entry_fee=event["entry_fee"],
                dress_code=event["dress_code"],
                entry_requirement=event["entry_requirement"]
            ))

        for sponsor in sponsors:

            session.add(Sponsor(
                venue_id=venue_ids[sponsor["venue"]],
                campaign=sponsor["campaign"],
                offer=sponsor["offer"],
                valid_until=sponsor["valid_until"]
            ))

        # Save everything at once
        session.commit()

        print("Demo data added!")
        print("Venues:", len(venues))
        print("Events:", len(events))
        print("Sponsors:", len(sponsors))
