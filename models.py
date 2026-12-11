
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import declarative_base
from databasefile import engine

Base = declarative_base()


# Venues

class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    category = Column(String)
    location = Column(String)
    capacity = Column(Integer)
    current_guests = Column(Integer)
    female = Column(Integer)
    male = Column(Integer)
    table_price = Column(Float)
    phone = Column(String, nullable=True)        # demo contact number
    booking_url = Column(String, nullable=True)  # demo booking link
    is_secret = Column(Boolean, default=False)   # speakeasy: hidden until found
    password = Column(String, nullable=True)     # speakeasy door password
    clue = Column(String, nullable=True)         # riddle that hints at the name
    owner_code = Column(String, nullable=True)   # code the venue owner logs in with
    owner_updated_at = Column(DateTime, nullable=True)  # last time the owner updated the numbers


# Individual tables

class Table(Base):
    __tablename__ = "tables"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    table_number = Column(Integer)
    status = Column(String, default="Available")
    expires_at = Column(DateTime, nullable=True)
    seats = Column(Integer, nullable=True)       # max people at this table
    is_vip = Column(Boolean, default=False)      # VIP table
    price = Column(Float, nullable=True)         # VIP price (normal tables use the venue price)


# Reservations

class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    table_id = Column(Integer, ForeignKey("tables.id"))
    customer_name = Column(String)
    telegram_id = Column(String)
    guests = Column(Integer)
    table_price = Column(Float)
    booking_fee = Column(Float)
    total_price = Column(Float)
    status = Column(String, default="Pending payment")
    created_at = Column(DateTime)
    expires_at = Column(DateTime)
    payment_link = Column(String, nullable=True)
    promo_code = Column(String, nullable=True)   # Tonight Baku offer used
    discount = Column(Float, nullable=True)      # money saved with the offer
    bottles_total = Column(Float, nullable=True) # pre-ordered food and bottles
    paid_at = Column(DateTime, nullable=True)    # when the (demo) payment was made
    reminded = Column(Boolean, default=False)    # "your hold ends soon" sent
    rating_asked = Column(Boolean, default=False) # "how was it?" sent


# Upcoming events

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    name = Column(String)
    date = Column(String)
    time = Column(String)
    music = Column(String)
    entry_fee = Column(Float)
    dress_code = Column(String)
    entry_requirement = Column(String)


# Sponsored campaigns

class Sponsor(Base):
    __tablename__ = "sponsors"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    campaign = Column(String)
    offer = Column(String)
    valid_until = Column(String)
    details = Column(String, nullable=True)            # full offer details
    promo_code = Column(String, nullable=True)         # e.g. TONIGHT15
    discount_percent = Column(Integer, nullable=True)  # % off the table, 0 if none


# Booking conversations - remembers where each Telegram user is in a booking

class BookingSession(Base):
    __tablename__ = "booking_sessions"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String, unique=True)
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=True)  # last venue viewed
    step = Column(String, nullable=True)        # None, "guests", "table" or "confirm"
    guests = Column(Integer, nullable=True)
    table_number = Column(Integer, nullable=True)
    updated_at = Column(DateTime, nullable=True)
    sponsor_id = Column(Integer, nullable=True)   # offer being used for this booking
    bottles = Column(String, nullable=True)       # pre-ordered bottle ids, e.g. "4,4,7"
    flash_venue_id = Column(Integer, nullable=True)  # flash deal waiting to be revealed
    flash_type = Column(String, nullable=True)       # "quiet" or "girls"
    language = Column(String, nullable=True)         # "en", "az" or "ru"
    last_options = Column(String, nullable=True)     # last suggested venue ids, for "poll"


# Menu, drinks and bottle list

class MenuItem(Base):
    __tablename__ = "menu_items"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    section = Column(String)      # "Food", "Drinks" or "Bottles"
    name = Column(String)
    price = Column(Float)


# Bottles pre-ordered with a reservation

class ReservationItem(Base):
    __tablename__ = "reservation_items"

    id = Column(Integer, primary_key=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id"))
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"))
    quantity = Column(Integer)
    price = Column(Float)


# "Tell me when table 4 is free"

class Waitlist(Base):
    __tablename__ = "waitlist"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    table_id = Column(Integer, ForeignKey("tables.id"))
    created_at = Column(DateTime)
    notified = Column(Boolean, default=False)


# Saved venues

class Favourite(Base):
    __tablename__ = "favourites"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String)
    venue_id = Column(Integer, ForeignKey("venues.id"))


# Secret bars a user has discovered

class UnlockedSecret(Base):
    __tablename__ = "unlocked_secrets"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String)
    venue_id = Column(Integer, ForeignKey("venues.id"))


# Ratings from people who booked through Baku Social

class BookingFeedback(Base):
    """How smooth the booking/payment was, 1-5 (tapped after paying)."""
    __tablename__ = "booking_feedback"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    score = Column(Integer)
    created_at = Column(DateTime)


class Rating(Base):
    __tablename__ = "ratings"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    stars = Column(Integer)
    created_at = Column(DateTime)


# Create all database tables

Base.metadata.create_all(engine)

print("All BakuSocial database tables created successfully!")
