# upgrade_v3.py
# Fills in the data for the v3 features. Safe to run more than once.
#   - an owner code for every venue (for the /owner commands)
#   - old bookings are marked as already reminded / asked for a rating,
#     so nobody gets messages about bookings made before this update
# All codes are demo data.

import re
from sqlalchemy.orm import Session

import migrate_columns  # noqa: F401  (adds the new columns first)
from databasefile import engine
from models import Venue, Reservation, Table


with Session(engine) as session:

    for venue in session.query(Venue).all():
        if not venue.owner_code:
            word = re.sub(r"[^A-Z]", "", venue.name.upper().replace("THE ", ""))[:5]
            venue.owner_code = word + "-" + str(1000 + venue.id * 37)
            print("Owner code:", venue.name, "->", venue.owner_code)

    # Clubs and lounges without VIP tables (fresh installs): the last 2 tables become VIP
    for venue in session.query(Venue).filter(Venue.category.in_(["Club", "Lounge"])).all():
        tables = session.query(Table).filter(Table.venue_id == venue.id).order_by(Table.table_number).all()
        if len(tables) >= 4 and not any(t.is_vip for t in tables):
            for table in tables[-2:]:
                table.is_vip = True
                table.seats = 10
                table.price = round(venue.table_price * 2.5)
            print("VIP tables:", venue.name)

    for reservation in session.query(Reservation).all():
        if reservation.reminded is None:
            reservation.reminded = True
        if reservation.rating_asked is None:
            reservation.rating_asked = True

    session.commit()

print("Upgrade v3 complete!")
