# upgrade_v2.py
# Upgrades the existing database for the new features. Safe to run more than once.
#   1. adds new columns to old tables (create_all only makes NEW tables)
#   2. seats + VIP tables, Tonight Baku offer details and promo codes
#   3. two secret speakeasy bars
#   4. a menu and bottle list for every venue
# All venues, prices, offers and passwords are fictional demo data.

import re
from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue, Table, Sponsor, MenuItem, Event


# 1. New columns (see migrate_columns.py)
import migrate_columns  # noqa: F401



# Seats per table, by venue type (first table, second table, ...)
SEATS = {
    "Club": [4, 4, 6, 6, 8, 8, 10, 10],
    "Lounge": [4, 4, 6, 6, 8, 10],
    "Bar": [2, 2, 4, 4, 6, 8],
    "Restaurant": [2, 4, 4, 6, 8, 10],
    "Speakeasy": [2, 2, 4, 4, 6]
}

# Menus by venue type: (section, name, base price in AZN)
MENUS = {
    "Club": [
        ("Drinks", "Signature cocktail", 22), ("Drinks", "Mocktail", 14), ("Drinks", "Beer", 10),
        ("Food", "Sushi platter", 55), ("Food", "Club sliders", 28),
        ("Bottles", "Premium vodka", 260), ("Bottles", "Champagne", 420),
        ("Bottles", "Single malt whisky", 340), ("Bottles", "Tequila reposado", 290)
    ],
    "Lounge": [
        ("Drinks", "Signature cocktail", 20), ("Drinks", "Mocktail", 13), ("Drinks", "Shisha", 45),
        ("Food", "Mezze platter", 38), ("Food", "Truffle fries", 18),
        ("Bottles", "Premium vodka", 230), ("Bottles", "Champagne", 380),
        ("Bottles", "Gin", 210)
    ],
    "Bar": [
        ("Drinks", "Classic cocktail", 16), ("Drinks", "Glass of wine", 12), ("Drinks", "Craft beer", 9),
        ("Food", "Cheese board", 26), ("Food", "Bar snacks", 14),
        ("Bottles", "House red wine", 65), ("Bottles", "Sparkling wine", 95),
        ("Bottles", "Whisky", 220)
    ],
    "Restaurant": [
        ("Food", "Plov", 18), ("Food", "Lula kebab", 16), ("Food", "Dolma", 12),
        ("Food", "Qutab (3 pcs)", 9), ("Food", "Pakhlava", 8),
        ("Drinks", "Pot of tea", 6), ("Drinks", "Fresh lemonade", 7), ("Drinks", "Ayran", 4),
        ("Bottles", "Red wine", 70), ("Bottles", "White wine", 65)
    ],
    "Speakeasy": [
        ("Drinks", "Old fashioned", 24), ("Drinks", "Bartender's choice", 28), ("Drinks", "Mocktail", 15),
        ("Food", "Oysters (6)", 48), ("Food", "Charcuterie", 30),
        ("Bottles", "Rare whisky", 450), ("Bottles", "Vintage champagne", 520)
    ]
}

# Secret speakeasy bars
SPEAKEASYS = [
    {"name": "The Hidden Archive", "location": "Old City", "capacity": 40, "current_guests": 28,
     "female": 14, "male": 14, "table_price": 150, "password": "midnight caravan",
     "clue": "📚 Behind a bookshelf in the Old City, stories are kept that nobody reads. "
             "What would you call a place that hides old records?",
     "event": {"name": "Archive Whisky Night", "date": "2026-12-18", "time": "22:00",
               "music": "Vinyl Blues", "entry_fee": 0, "dress_code": "Vintage",
               "entry_requirement": "21+, password required"}},
    {"name": "Room 9", "location": "Nizami Street", "capacity": 30, "current_guests": 12,
     "female": 7, "male": 5, "table_price": 120, "password": "nine lanterns",
     "clue": "🚪 A laundromat on Nizami Street has eight washing machines... "
             "but the door at the back has a different number. Which room is it?",
     "event": {"name": "Room 9 Jazz After Dark", "date": "2026-12-20", "time": "23:30",
               "music": "Late-night Jazz", "entry_fee": 20, "dress_code": "Smart",
               "entry_requirement": "21+, password required"}}
]


def price_factor(venue):
    """Pricier venues have a pricier menu (between 0.7x and 1.5x)."""
    factor = venue.table_price / 200
    return max(0.7, min(1.5, factor))


with Session(engine) as session:

    # 2. Speakeasys
    for data in SPEAKEASYS:
        exists = session.query(Venue.id).filter(Venue.name == data["name"]).first()
        if exists:
            continue

        venue = Venue(
            name=data["name"], category="Speakeasy", location=data["location"],
            capacity=data["capacity"], current_guests=data["current_guests"],
            female=data["female"], male=data["male"], table_price=data["table_price"],
            phone=None, booking_url=None,
            is_secret=True, password=data["password"], clue=data["clue"]
        )
        session.add(venue)
        session.flush()

        statuses = ["Available", "Occupied", "Available", "Occupied", "Available"]
        number = 1
        for status in statuses:
            session.add(Table(venue_id=venue.id, table_number=number, status=status))
            number += 1

        session.add(Event(venue_id=venue.id, **data["event"]))
        print("Added secret bar:", data["name"])

    session.flush()

    # Normal venues are not secret
    for venue in session.query(Venue).filter(Venue.is_secret.is_(None)).all():
        venue.is_secret = False

    # 3. Seats and VIP tables
    for venue in session.query(Venue).all():

        tables = (
            session.query(Table)
            .filter(Table.venue_id == venue.id)
            .order_by(Table.table_number)
            .all()
        )
        pattern = SEATS.get(venue.category, [2, 4, 4, 6, 6, 8])

        for i, table in enumerate(tables):

            if table.seats is None:
                table.seats = pattern[min(i, len(pattern) - 1)]

            if table.is_vip is None:
                # Clubs and lounges: the last 2 tables are VIP
                is_last_two = i >= len(tables) - 2
                table.is_vip = venue.category in ["Club", "Lounge"] and is_last_two
                if table.is_vip:
                    table.seats = 10
                    table.price = round(venue.table_price * 2.5)

    # 4. Offer details and promo codes
    for sponsor in session.query(Sponsor).all():

        if sponsor.promo_code is None:

            # Only offers about tables change the table price (e.g. "15% off VIP table bookings")
            percent = re.search(r"(\d+)%", sponsor.offer or "")
            about_tables = "table" in (sponsor.offer or "").lower()
            sponsor.discount_percent = int(percent.group(1)) if percent and about_tables else 0

            first_word = (sponsor.campaign or "DEAL").split()[0]
            word = re.sub(r"[^A-Z]", "", first_word.upper())[:7] or "DEAL"
            sponsor.promo_code = "TB" + word + (str(sponsor.discount_percent) if sponsor.discount_percent else "")

        if sponsor.details is None:
            venue = session.get(Venue, sponsor.venue_id)
            how = (
                f"{sponsor.discount_percent}% comes off your table price automatically "
                "when you book through Baku Social with this offer."
                if sponsor.discount_percent else
                "Show your booking and the code at the door to claim it."
            )
            sponsor.details = (
                f"{sponsor.offer}. Valid at {venue.name if venue else 'the venue'} "
                f"until {sponsor.valid_until}. {how} One code per booking; "
                "can't be combined with other offers."
            )

    # 5. Menus and bottle lists
    for venue in session.query(Venue).all():

        has_menu = session.query(MenuItem.id).filter(MenuItem.venue_id == venue.id).first()
        if has_menu:
            continue

        factor = price_factor(venue)
        for section, name, base in MENUS.get(venue.category, MENUS["Bar"]):
            session.add(MenuItem(
                venue_id=venue.id, section=section, name=name,
                price=float(round(base * factor))
            ))
        print("Added menu:", venue.name)

    session.commit()

print("Upgrade complete!")
