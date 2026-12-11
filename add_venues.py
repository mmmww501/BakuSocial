# add_venues.py
# Adds more made-up venues (with tables, events and Tonight Baku offers)
# so the bot has a bigger list of places. Safe to run more than once:
# venues that already exist are skipped.
# All venues, numbers, links and offers are fictional demo data.

from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue, Table, Event, Sponsor


new_venues = [
    {"name": "Pulse Club", "category": "Club", "location": "Port Baku",
     "capacity": 350, "current_guests": 290, "female": 150, "male": 140, "table_price": 400,
     "tables": ["Occupied", "Occupied", "Available", "Reserved", "Occupied", "Available", "Occupied", "Occupied"],
     "event": {"name": "Pulse Techno Night", "date": "2026-12-13", "time": "23:30", "music": "Techno",
               "entry_fee": 40, "dress_code": "All black", "entry_requirement": "21+"},
     "sponsor": {"campaign": "Early Bird", "offer": "Free entry before midnight", "valid_until": "2026-12-31"}},

    {"name": "Orbit Club", "category": "Club", "location": "Nizami Street",
     "capacity": 250, "current_guests": 120, "female": 70, "male": 50, "table_price": 280,
     "tables": ["Available", "Occupied", "Available", "Available", "Occupied", "Available"],
     "event": {"name": "Orbit Afro House Friday", "date": "2026-12-18", "time": "23:00", "music": "Afro House",
               "entry_fee": 25, "dress_code": "Smart Casual", "entry_requirement": "18+"},
     "sponsor": {"campaign": "Ladies Night", "offer": "Free welcome drink for ladies on Thursdays", "valid_until": "2026-12-31"}},

    {"name": "Neon Garage", "category": "Club", "location": "Sahil",
     "capacity": 300, "current_guests": 60, "female": 25, "male": 35, "table_price": 250,
     "tables": ["Available", "Available", "Occupied", "Available", "Available", "Available"],
     "event": {"name": "Neon Hip-Hop Takeover", "date": "2026-12-20", "time": "22:00", "music": "Hip-Hop and R&B",
               "entry_fee": 20, "dress_code": "Streetwear", "entry_requirement": "18+"},
     "sponsor": {"campaign": "Group Pass", "offer": "Groups of 5 get one free entry", "valid_until": "2026-12-28"}},

    {"name": "Amber Rooftop", "category": "Bar", "location": "Baku Boulevard",
     "capacity": 120, "current_guests": 95, "female": 50, "male": 45, "table_price": 180,
     "tables": ["Occupied", "Available", "Occupied", "Occupied", "Available", "Reserved"],
     "event": {"name": "Sunset Sessions", "date": "2026-12-14", "time": "18:00", "music": "Chill House",
               "entry_fee": 0, "dress_code": "Casual", "entry_requirement": "18+"},
     "sponsor": {"campaign": "Golden Hour", "offer": "2-for-1 mocktails from 6 to 8 pm", "valid_until": "2026-12-31"}},

    {"name": "Icheri Wine Bar", "category": "Bar", "location": "Old City",
     "capacity": 60, "current_guests": 22, "female": 12, "male": 10, "table_price": 90,
     "tables": ["Available", "Available", "Occupied", "Available", "Available"],
     "event": {"name": "Old City Wine Tasting", "date": "2026-12-16", "time": "20:00", "music": "Acoustic",
               "entry_fee": 35, "dress_code": "Smart Casual", "entry_requirement": "18+, reservation required"},
     "sponsor": {"campaign": "Cheese Board", "offer": "Free cheese board with any bottle", "valid_until": "2026-12-24"}},

    {"name": "Nizami Jazz Room", "category": "Bar", "location": "Nizami Street",
     "capacity": 90, "current_guests": 70, "female": 30, "male": 40, "table_price": 140,
     "tables": ["Occupied", "Available", "Occupied", "Available", "Occupied", "Occupied"],
     "event": {"name": "Live Jazz Quartet", "date": "2026-12-17", "time": "21:00", "music": "Live Jazz",
               "entry_fee": 15, "dress_code": "Smart Casual", "entry_requirement": "18+"},
     "sponsor": {"campaign": "Jazz Wednesdays", "offer": "Half-price desserts during live sets", "valid_until": "2026-12-30"}},

    {"name": "Boulevard Social", "category": "Lounge", "location": "Baku Boulevard",
     "capacity": 150, "current_guests": 80, "female": 45, "male": 35, "table_price": 220,
     "tables": ["Available", "Occupied", "Available", "Available", "Reserved", "Available"],
     "event": {"name": "Shisha and Vinyl Night", "date": "2026-12-15", "time": "21:00", "music": "Disco and Funk",
               "entry_fee": 0, "dress_code": "Casual", "entry_requirement": "18+"},
     "sponsor": {"campaign": "Lounge Weekdays", "offer": "10% off tables Monday to Thursday", "valid_until": "2026-12-31"}},

    {"name": "Velour Lounge", "category": "Lounge", "location": "Flame Towers",
     "capacity": 110, "current_guests": 100, "female": 55, "male": 45, "table_price": 350,
     "tables": ["Occupied", "Occupied", "Reserved", "Occupied", "Available", "Occupied"],
     "event": {"name": "Velour New Year Preview", "date": "2026-12-27", "time": "22:00", "music": "Deep House",
               "entry_fee": 50, "dress_code": "Elegant", "entry_requirement": "21+"},
     "sponsor": {"campaign": "Skyline View", "offer": "Free dessert platter with window tables", "valid_until": "2026-12-27"}},

    {"name": "Saffron Kitchen", "category": "Restaurant", "location": "Old City",
     "capacity": 80, "current_guests": 50, "female": 26, "male": 24, "table_price": 80,
     "tables": ["Available", "Occupied", "Occupied", "Available", "Available", "Occupied"],
     "event": {"name": "Plov and Mugham Evening", "date": "2026-12-21", "time": "19:30", "music": "Mugham",
               "entry_fee": 45, "dress_code": "Casual", "entry_requirement": "Reservation required"},
     "sponsor": {"campaign": "Family Feast", "offer": "Free tea and pakhlava for tables of 4+", "valid_until": "2026-12-31"}},

    {"name": "Sahil Grill House", "category": "Restaurant", "location": "Sahil",
     "capacity": 140, "current_guests": 35, "female": 15, "male": 20, "table_price": 70,
     "tables": ["Available", "Available", "Available", "Occupied", "Available", "Available"],
     "event": {"name": "Kebab Masterclass", "date": "2026-12-19", "time": "18:00", "music": "Background Lounge",
               "entry_fee": 30, "dress_code": "Casual", "entry_requirement": "Reservation required"},
     "sponsor": {"campaign": "Grill Lunch", "offer": "15% off lunch menu on weekdays", "valid_until": "2026-12-31"}},

    {"name": "Torgovaya Bistro", "category": "Restaurant", "location": "Nizami Street",
     "capacity": 70, "current_guests": 66, "female": 36, "male": 30, "table_price": 60,
     "tables": ["Occupied", "Occupied", "Available", "Occupied", "Occupied"],
     "event": {"name": "Bistro Brunch Club", "date": "2026-12-14", "time": "11:00", "music": "Acoustic",
               "entry_fee": 25, "dress_code": "Casual", "entry_requirement": "Reservation required"},
     "sponsor": {"campaign": "Brunch Deal", "offer": "Free fresh juice with any brunch set", "valid_until": "2026-12-28"}}
]


with Session(engine) as session:

    added = 0
    number = 1   # for the demo phone numbers

    for data in new_venues:

        number += 1

        exists = session.query(Venue.id).filter(Venue.name == data["name"]).first()
        if exists:
            print("Already exists:", data["name"])
            continue

        slug = data["name"].lower().replace(" ", "-")

        venue = Venue(
            name=data["name"],
            category=data["category"],
            location=data["location"],
            capacity=data["capacity"],
            current_guests=data["current_guests"],
            female=data["female"],
            male=data["male"],
            table_price=data["table_price"],
            phone="+994 50 000 01 " + str(number).zfill(2),
            booking_url="https://example.com/book/" + slug
        )
        session.add(venue)
        session.flush()  # gives the venue its id

        table_number = 1
        for status in data["tables"]:
            session.add(Table(venue_id=venue.id, table_number=table_number, status=status))
            table_number += 1

        event = data["event"]
        session.add(Event(venue_id=venue.id, **event))

        sponsor = data["sponsor"]
        session.add(Sponsor(venue_id=venue.id, **sponsor))

        added += 1
        print("Added:", data["name"])

    session.commit()

print("New venues added:", added)
