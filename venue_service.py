# venue_service.py
# The "brain" of Baku Social. Plain Python functions that read the database
# and build answers. api.py (FastAPI) calls these functions.
# All venues, statistics, offers and passwords are fictional demo data.

import os
import random
import re
from datetime import datetime, timedelta
from difflib import get_close_matches
from urllib.parse import quote_plus

from models import (Venue, Table, Event, Sponsor, Reservation, BookingSession,
                    MenuItem, ReservationItem, Waitlist, Favourite, UnlockedSecret)
from ai_promo import write_promo
import features as ft
import telegram_poll
import translator


BOOKING_FEE_RATE = 0.03   # 3% booking fee
HOLD_HOURS = 2            # how long a reserved table is held for payment
FLASH_CHANCE = 0.3        # how often a surprise flash deal teaser appears
SPONSOR_BRAND = "Tonight Baku"
ADS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ads")

CATEGORY_WORDS = {
    "clubs": "Club", "club": "Club",
    "bars": "Bar", "bar": "Bar",
    "restaurants": "Restaurant", "restaurant": "Restaurant",
    "lounges": "Lounge", "lounge": "Lounge"
}

EVENT_WORDS = ["event", "events", "party", "parties", "parites", "partys", "upcoming"]
BOOK_WORDS = ["book", "booking", "reserve", "reservation", "table"]
BUSY_WORDS = ["busiest", "busy", "popular", "packed", "hot", "lively"]
QUIET_WORDS = ["quiet", "quietest", "calm", "empty", "chill"]
TONIGHT_WORDS = ["tonight", "today", "tomorrow", "now"]
SECRET_WORDS = ["secret", "secrets", "speakeasy", "speakeasys", "speakeasies", "hidden"]
MENU_WORDS = ["menu", "menus", "bottle", "bottles", "drinks", "food", "prices"]
OFFER_WORDS = ["offer", "offers", "deal", "deals", "promo", "promos", "discount", "discounts", "campaign", "campaigns"]
REVEAL_WORDS = ["reveal", "unlock", "coupon"]
CANCEL_WORDS = ["cancel", "stop", "no thanks"]
SKIP_WORDS = ["skip", "no", "none", "nothing", "n", "no thanks"]
# "done" / "that's it" at the bottles step also means: go to the summary
BOTTLES_DONE_WORDS = SKIP_WORDS + ["done", "that's it", "thats it", "that is it", "finish", "finished",
                                   "ok", "okay", "next", "continue", "yes", "y", "nope", "all good"]
YES_WORDS = ["yes", "y", "yeah", "yep", "sure", "ok", "confirm"]
NO_WORDS = ["no", "n", "nope"]

NOT_FOUND = ("😕 Sorry, I couldn't find that.\n"
             "Type venues to see all venues, events for parties, or help.")

HELP_TEXT = (
    "👋 Welcome to Baku Social!\n"
    "See how busy Baku's restaurants, bars, lounges and clubs are, "
    "and book a table right here.\n\n"
    "🎵 Not sure where to go?\n"
    "• tell me your music: into rap · techno · house · jazz · r&b\n\n"
    "🔎 Explore\n"
    "• a venue name, e.g. velvet bar\n"
    "• how busy is pulse club?\n"
    "• venues · clubs · bars · lounges · restaurants\n"
    "• bars in old city · clubs in port baku\n"
    "• busiest · quiet places · tonight\n"
    "• events · or an event name\n"
    "• menu pulse club\n"
    "• offers · offer 3\n"
    "• secret bars 🤫\n\n"
    "📅 Book\n"
    "• book velvet bar · tap 📅 Book a table\n"
    "• my bookings · history · cancel\n\n"
    "❤️ Saved\n"
    "• tap ❤️ Save · my favourites\n\n"
    "⚡ Flash deals pop up at random - reply reveal to unlock them.\n\n"
    "ℹ️ All statistics are demo data."
)


# Small helpers

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10}

PEOPLE_PATTERN = (r"(for\s+)?(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*"
                  r"(people|persons|person|guests|guest|pax|ppl|of us)?")


def first_number(text):
    """'4 people' -> 4, 'table 2' -> 2, 'six of us' -> 6, 'hello' -> None"""
    match = re.search(r"\d+", text)
    if match:
        return int(match.group())
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return None


def is_people_answer(text):
    """'4', '4 people', 'six', 'for 6 guests' -> True"""
    return re.fullmatch(PEOPLE_PATTERN, text.strip().lower()) is not None


def has_word(text, words):
    """True if any of the words appears as a separate word in the text."""
    text_words = re.findall(r"[a-z0-9]+", text.lower())
    for word in words:
        if word in text_words:
            return True
    return False


def category_in_text(text):
    """'bars in old city' -> 'Bar'"""
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in CATEGORY_WORDS:
            return CATEGORY_WORDS[word]
    return None


def money(amount):
    return f"{amount:.2f} AZN"


def today():
    return datetime.now().date().isoformat()


# Who can see which venues (secret bars stay hidden until found)

def public_venues(session):
    return session.query(Venue).filter(Venue.is_secret.isnot(True))


def unlocked_ids(session, chat):
    if chat is None:
        return []
    rows = (
        session.query(UnlockedSecret.venue_id)
        .filter(UnlockedSecret.telegram_id == chat.telegram_id)
        .all()
    )
    return [row[0] for row in rows]


def searchable_venues(session, chat):
    """Public venues plus the secret bars this user has unlocked."""
    venues = public_venues(session).all()
    ids = unlocked_ids(session, chat)
    if ids:
        venues += session.query(Venue).filter(Venue.id.in_(ids)).all()
    return venues


# Searching

def match_venue(venues, user_text):
    """Find a venue in a list no matter how it is written (capitals, extra words, typos)."""

    search = user_text.strip().lower()

    if search == "":
        return None

    # 1. Exact name: "VELVET BAR" -> Velvet Bar
    for venue in venues:
        if venue.name.lower() == search:
            return venue

    # 2. Part of a name: "velvet" -> Velvet Bar
    if len(search) >= 3:
        for venue in venues:
            if search in venue.name.lower():
                return venue

    # 3. Name inside a sentence: "how busy is velvet bar tonight?"
    for venue in venues:
        if venue.name.lower() in search:
            return venue

    # 4. Small typo: "velvt bar" -> Velvet Bar
    names = [venue.name.lower() for venue in venues]
    close = get_close_matches(search, names, n=1, cutoff=0.8)
    if close:
        for venue in venues:
            if venue.name.lower() == close[0]:
                return venue

    return None


def find_venue(session, user_text, chat=None):
    return match_venue(searchable_venues(session, chat), user_text)


def guess_secret(session, user_text):
    """Did the user name a secret bar? 'room 9', 'the hidden archive', 'hidden archive'"""

    search = user_text.strip().lower()
    secrets = session.query(Venue).filter(Venue.is_secret.is_(True)).all()

    for venue in secrets:
        name = venue.name.lower()
        short = name.replace("the ", "")
        if search in [name, short] or name in search or (len(short) > 5 and short in search):
            return venue

    names = [venue.name.lower() for venue in secrets]
    close = get_close_matches(search, names, n=1, cutoff=0.75)
    if close:
        for venue in secrets:
            if venue.name.lower() == close[0]:
                return venue

    return None


def find_event(session, user_text):
    """Find an event by name, also with small typos: 'mmindnight house party'."""

    search = user_text.strip().lower()
    events = session.query(Event).all()

    for event in events:
        if event.name.lower() == search or event.name.lower() in search:
            return event

    names = [event.name.lower() for event in events]
    close = get_close_matches(search, names, n=1, cutoff=0.8)
    if close:
        for event in events:
            if event.name.lower() == close[0]:
                return event

    return None


def find_area(session, user_text):
    """'bars in old city' -> 'Old City' (an area some venues are in)."""

    search = user_text.strip().lower()
    areas = []

    for (location,) in public_venues(session).with_entities(Venue.location).distinct().all():
        if location:
            areas.append(location)

    for area in areas:
        if area.lower() in search:
            return area

    # one word of an area: "boulevard", "nizami"
    for area in areas:
        for word in area.lower().split():
            if len(word) >= 5 and has_word(search, [word]):
                return area

    return None


def find_sponsor_in_text(session, lowered):
    """'offer 3' or a promo code like 'tbvip15' -> that Sponsor"""

    match = re.search(r"offer\s*#?(\d+)", lowered)
    if match:
        return session.get(Sponsor, int(match.group(1)))

    for sponsor in session.query(Sponsor).all():
        if sponsor.promo_code and has_word(lowered, [sponsor.promo_code.lower()]):
            return sponsor

    return None


# Statistics

def venue_stats(venue):
    """Occupancy, free places, gender ratio and status (same rules as main.py)."""

    capacity = venue.capacity
    guests = venue.current_guests

    occupancy = guests / capacity * 100 if capacity > 0 else 0
    available = capacity - guests

    female_ratio = venue.female / guests * 100 if guests > 0 else 0
    male_ratio = venue.male / guests * 100 if guests > 0 else 0

    if occupancy >= 90:
        status = "Almost full"
    elif occupancy >= 70:
        status = "Busy"
    elif occupancy >= 40:
        status = "Moderate"
    else:
        status = "Quiet"

    return {
        "occupancy": round(occupancy, 1),
        "available": available,
        "female_ratio": round(female_ratio, 1),
        "male_ratio": round(male_ratio, 1),
        "status": status
    }


def free_expired_tables(session, venue):
    """Reserved tables whose hold has run out become Available again."""

    tables = (
        session.query(Table)
        .filter(Table.venue_id == venue.id)
        .order_by(Table.table_number)
        .all()
    )

    for table in tables:
        if table.status == "Reserved" and table.expires_at is not None:
            if table.expires_at <= datetime.now():
                table.status = "Available"
                table.expires_at = None

    session.flush()
    return tables


def maps_link(venue):
    """Google Maps search link for directions."""
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
        venue.name + ", " + venue.location + ", Baku"
    )


def table_price(venue, table):
    if table is not None and table.is_vip and table.price:
        return table.price
    return venue.table_price


def venue_to_dict(session, venue):
    """Everything about one venue as a dictionary (FastAPI turns it into JSON)."""

    tables = free_expired_tables(session, venue)

    table_list = []
    for table in tables:
        table_list.append({
            "number": table.table_number,
            "status": table.status,
            "seats": table.seats,
            "vip": bool(table.is_vip),
            "price": table_price(venue, table)
        })

    info = {
        "id": venue.id,
        "name": venue.name,
        "category": venue.category,
        "location": venue.location,
        "capacity": venue.capacity,
        "current_guests": venue.current_guests,
        "table_price": venue.table_price,
        "phone": venue.phone,
        "booking_url": venue.booking_url,
        "maps_url": maps_link(venue),
        "tables": table_list,
        "secret": bool(venue.is_secret),
        "demo_data": True
    }

    info.update(venue_stats(venue))
    return info


# Events

def event_to_dict(session, event):

    venue = session.get(Venue, event.venue_id)

    return {
        "name": event.name,
        "venue": venue.name if venue else "Unknown",
        "secret": bool(venue and venue.is_secret),
        "date": event.date,
        "time": event.time,
        "music": event.music,
        "entry_fee": event.entry_fee,
        "dress_code": event.dress_code,
        "entry_requirement": event.entry_requirement
    }


def list_events(session, include_secret=False):

    results = []

    for event in session.query(Event).order_by(Event.date, Event.time).all():
        info = event_to_dict(session, event)
        if include_secret or not info["secret"]:
            results.append(info)

    return results


# Tonight Baku offers

def regular_sponsors(session):
    """Normal offers (flash deals start with ⚡ and stay private to whoever revealed them)."""
    return session.query(Sponsor).filter(~Sponsor.campaign.like("⚡%"))


def ad_file(session, sponsor):
    """The picture ad for an offer, if one was made: ads/<venue>-<campaign>.png"""

    venue = session.get(Venue, sponsor.venue_id)
    if venue is None:
        return None

    slug = re.sub(r"[^a-z0-9]+", "-", (venue.name + " " + sponsor.campaign).lower()).strip("-")
    path = os.path.join(ADS_FOLDER, slug + ".png")

    if os.path.exists(path):
        return path
    return None


def sponsor_to_dict(session, sponsor):

    venue = session.get(Venue, sponsor.venue_id)
    venue_name = venue.name if venue else "Partner venue"

    return {
        "id": sponsor.id,
        "brand": SPONSOR_BRAND,
        "venue": venue_name,
        "campaign": sponsor.campaign,
        "offer": sponsor.offer,
        "valid_until": sponsor.valid_until,
        "details": sponsor.details,
        "promo_code": sponsor.promo_code,
        "discount_percent": sponsor.discount_percent or 0,
        "message": write_promo(venue_name, sponsor.campaign, sponsor.offer),
        "has_picture": ad_file(session, sponsor) is not None,
        "demo_ad": True
    }


def pick_sponsor(session, exclude_venue_id=None):
    """A random offer from a DIFFERENT venue than the one being viewed."""

    query = regular_sponsors(session)

    if exclude_venue_id is not None:
        query = query.filter(Sponsor.venue_id != exclude_venue_id)

    sponsors = query.all()

    if len(sponsors) == 0:
        return None

    return sponsor_to_dict(session, random.choice(sponsors))


def offers_message(session):

    lines = ["✨ " + SPONSOR_BRAND.upper() + " OFFERS", ""]

    for sponsor in regular_sponsors(session).order_by(Sponsor.id).all():
        venue = session.get(Venue, sponsor.venue_id)
        lines.append(str(sponsor.id) + ". " + (venue.name if venue else "?")
                     + " — " + sponsor.campaign + ": " + sponsor.offer)

    lines.append("")
    lines.append("Type offer + number for details, e.g. offer 1")
    return "\n".join(lines)


def offer_details_message(info):

    lines = [
        "✨ " + info["brand"] + " · " + info["campaign"],
        "📍 " + info["venue"],
        "",
        "🎁 " + info["offer"],
        "",
        info["details"] or "",
        "",
        "🏷 Promo code: " + (info["promo_code"] or "-"),
        "⏳ Valid until " + info["valid_until"],
        "",
        "Tap 📅 Book with offer, or type book " + info["venue"].lower()
        + " " + (info["promo_code"] or "").lower()
    ]
    return "\n".join(lines)


def offer_expired(sponsor):
    return bool(sponsor.valid_until) and sponsor.valid_until < today()


# Flash deals

def maybe_flash_teaser(session, chat, exclude_venue_id=None):
    """Sometimes add a surprise deal for a quiet place, or a girls' night."""

    if chat is None or random.random() > FLASH_CHANCE:
        return ""

    venues = [v for v in public_venues(session).all() if v.id != exclude_venue_id]

    quiet = [v for v in venues if venue_stats(v)["occupancy"] < 50]
    need_girls = [v for v in venues
                  if v.category in ["Club", "Bar", "Lounge"] and v.current_guests > 0
                  and venue_stats(v)["female_ratio"] < 45]

    options = []
    if quiet:
        options.append(("quiet", min(quiet, key=lambda v: venue_stats(v)["occupancy"])))
    if need_girls:
        options.append(("girls", random.choice(need_girls)))

    if len(options) == 0:
        return ""

    kind, venue = random.choice(options)
    chat.flash_venue_id = venue.id
    chat.flash_type = kind

    if kind == "quiet":
        teaser = venue.name + " is quiet right now and wants you in... a secret coupon is waiting."
    else:
        teaser = "Girls' night at " + venue.name + "! A free-drinks deal is waiting..."

    return "\n\n⚡ FLASH DEAL · " + SPONSOR_BRAND + "\n" + teaser + "\nReply reveal to unlock it 👀"


def reveal_flash(session, chat, reply):

    if chat is None or not chat.flash_venue_id:
        return "No flash deal waiting right now - keep exploring, they pop up at random ⚡"

    venue = session.get(Venue, chat.flash_venue_id)
    kind = chat.flash_type
    chat.flash_venue_id = None
    chat.flash_type = None

    if venue is None:
        return "That deal has gone, sorry! Keep exploring ⚡"

    word = re.sub(r"[^A-Z]", "", venue.name.upper().split()[0])[:7]

    if kind == "girls":
        code = "GIRLS" + word
        campaign = "⚡ Girls Night"
        offer = "Free welcome drinks for ladies tonight"
        percent = 0
        how = "Show this code at the door - every lady in your group gets a free welcome drink."
    else:
        code = "FLASH15" + word
        campaign = "⚡ Flash Deal"
        offer = "15% off your table tonight"
        percent = 15
        how = "15% comes off your table automatically when you book with this code."

    sponsor = session.query(Sponsor).filter(Sponsor.promo_code == code).first()

    if sponsor is None:
        sponsor = Sponsor(venue_id=venue.id, campaign=campaign, offer=offer,
                          promo_code=code, discount_percent=percent)
        session.add(sponsor)

    sponsor.valid_until = today()
    sponsor.details = offer + " at " + venue.name + ". " + how + " Valid tonight only."
    session.flush()

    header = ("🎉 DEAL UNLOCKED!\n"
              "🏷 Your code: " + code + "\n"
              "🎁 " + offer + " at " + venue.name + "\n"
              "⏳ Valid tonight only. " + how + "\n\n")

    return venue_card(session, chat, venue, reply, sponsor=sponsor, header=header)


# Menus

def menu_items(session, venue):
    return (
        session.query(MenuItem)
        .filter(MenuItem.venue_id == venue.id)
        .order_by(MenuItem.id)
        .all()
    )


def bottles(session, venue):
    return [item for item in menu_items(session, venue) if item.section == "Bottles"]


def menu_message(session, venue):

    items = menu_items(session, venue)

    if len(items) == 0:
        return "No menu for " + venue.name + " yet."

    lines = ["🍸 " + venue.name.upper() + " — MENU (demo prices)"]

    for section, icon in [("Food", "🍽"), ("Drinks", "🍹"), ("Bottles", "🍾")]:
        section_items = [item for item in items if item.section == section]
        if section_items:
            lines.append("")
            lines.append(icon + " " + section.upper())
            for item in section_items:
                lines.append("• " + item.name + " — " + money(item.price))

    lines.append("")
    lines.append("📅 Type book " + venue.name.lower() + " - you can pre-order bottles with your table.")
    return "\n".join(lines)


# Telegram messages

def status_emoji(status):

    if status == "Almost full":
        return "🔴"
    elif status == "Busy":
        return "🟠"
    elif status == "Moderate":
        return "🟡"
    else:
        return "🟢"


def table_emoji(status):

    if status == "Available":
        return "🟢"
    elif status == "Occupied":
        return "🔴"
    else:
        return "🟡"


def seats_text(table):
    """Table 3 with 6 seats -> '3 (6 seats)'"""
    return str(table.table_number) + " (" + str(table.seats or "?") + " seats)"


def tables_lines(venue, tables):
    """Tables grouped by status, so it's easy to see what's free."""

    normal = [t for t in tables if not t.is_vip]
    vip_tables = [t for t in tables if t.is_vip]

    lines = ["🪑 TABLES"]
    for status, label in [("Available", "🟢 Free"), ("Reserved", "🟡 Reserved"), ("Occupied", "🔴 Taken")]:
        group = [seats_text(t) for t in normal if t.status == status]
        if group:
            lines.append(label + ": " + ", ".join(group))

    if vip_tables:
        names = {"Available": "free", "Reserved": "reserved", "Occupied": "taken"}
        vip = [table_emoji(t.status) + " " + str(t.table_number) + " " + names.get(t.status, t.status.lower())
               for t in vip_tables]
        lines.append("⭐ VIP (" + str(vip_tables[0].seats) + " seats, "
                     + money(table_price(venue, vip_tables[0])) + "): " + ", ".join(vip))
    return lines


def venue_message(session, venue, info, is_favourite):
    """Turn a venue into the text the bot sends."""

    lines = [
        ("🤫 " if info["secret"] else "📍 ") + info["name"] + " — " + info["location"],
        info["category"] + " · Demo data" + ("  ❤️ Saved" if is_favourite else ""),
        "",
        status_emoji(info["status"]) + " " + info["status"]
        + " — " + str(info["occupancy"]) + "% full",
        "🪑 Free places: " + str(info["available"]),
        "👩 Female " + str(info["female_ratio"]) + "%  ·  👨 Male "
        + str(info["male_ratio"]) + "%",
        "💳 Table price: " + money(info["table_price"])
    ]

    rating = ft.rating_line(session, venue)
    if rating:
        lines.append(rating)

    tables = free_expired_tables(session, venue)
    if tables:
        lines.append("")
        lines.extend(tables_lines(venue, tables))

    lines.append("")
    lines.append(ft.ride_line(venue))
    lines.append(ft.peak_line(venue, venue_stats(venue)))

    lines.append("📱 Have you tried our app yet? App Store · Google Play (demo)")
    if info["secret"]:
        lines.append("🔑 Book a table to get tonight's door password.")
    elif info["phone"]:
        lines.append("📞 Call now: " + info["phone"])

    return "\n".join(lines)


def event_lines(event):

    if event["entry_fee"] == 0:
        fee = "Free entry"
    else:
        fee = money(event["entry_fee"])

    return [
        "🎶 " + event["name"],
        "📍 " + event["venue"],
        "🗓 " + event["date"] + " at " + event["time"],
        "🎧 " + event["music"],
        "🎟 " + fee + " · 👔 " + event["dress_code"],
        "✅ " + event["entry_requirement"]
    ]


def events_message(events, show_all=False, title="🎉 UPCOMING EVENTS (demo)"):

    if len(events) == 0:
        return "No upcoming events right now."

    lines = [title]

    shown = events if show_all else events[:6]

    for event in shown:
        lines.append("")
        lines.extend(event_lines(event))

    lines.append("")
    if len(shown) < len(events):
        lines.append("+ " + str(len(events) - len(shown)) + " more - type all events to see them.")
    lines.append("Type an event name for details.")
    return "\n".join(lines)


def single_event_message(event):

    lines = ["🎉 EVENT"]
    lines.extend(event_lines(event))
    lines.append("")
    lines.append("📅 Type book " + event["venue"].lower() + " to reserve a table.")
    return "\n".join(lines)


def venue_list_message(venues, title):

    if len(venues) == 0:
        return "No venues found."

    lines = [title, ""]

    for venue in venues:
        stats = venue_stats(venue)
        lines.append(
            status_emoji(stats["status"]) + " " + venue.name
            + " (" + venue.category + ", " + venue.location + ") — "
            + str(stats["occupancy"]) + "%"
        )

    lines.append("")
    lines.append("Type a name to see details.")
    return "\n".join(lines)


def ranked_message(session, busiest, limit=5):
    """Top busiest or quietest venues right now."""

    venues = public_venues(session).all()
    venues.sort(key=lambda v: venue_stats(v)["occupancy"], reverse=busiest)

    if busiest:
        title = "🔥 BUSIEST RIGHT NOW (demo)"
    else:
        title = "😌 QUIETEST RIGHT NOW (demo)"

    return venue_list_message(venues[:limit], title)


def tonight_message(session):
    """Events today and tomorrow, plus the busiest spots right now."""

    now = datetime.now().date()
    days = [now.isoformat(), (now + timedelta(days=1)).isoformat()]

    events = [e for e in list_events(session) if e["date"] in days]

    lines = []
    if events:
        lines.append(events_message(events, show_all=True, title="🌙 TONIGHT & TOMORROW"))
    else:
        upcoming = [e for e in list_events(session) if e["date"] >= days[0]]
        lines.append("🌙 No events tonight or tomorrow.")
        if upcoming:
            lines.append("Next up: " + upcoming[0]["name"] + " at " + upcoming[0]["venue"]
                         + " on " + upcoming[0]["date"] + ".")

    lines.append("")
    lines.append(ranked_message(session, busiest=True, limit=3))
    return "\n".join(lines)


def sponsor_block(sponsor):
    """Text version of an ad (used when there is no picture)."""

    if sponsor is None:
        return ""

    return (
        "\n\n— — — — —\n"
        "📢 " + sponsor["brand"] + " · Sponsored\n"
        + sponsor["message"] + "\n"
        + "Valid until " + sponsor["valid_until"] + " · type offer " + str(sponsor["id"])
    )


# Favourites

def is_favourite(session, chat, venue):
    if chat is None:
        return False
    return (
        session.query(Favourite.id)
        .filter(Favourite.telegram_id == chat.telegram_id, Favourite.venue_id == venue.id)
        .first()
        is not None
    )


def toggle_favourite(session, chat, venue):

    row = (
        session.query(Favourite)
        .filter(Favourite.telegram_id == chat.telegram_id, Favourite.venue_id == venue.id)
        .first()
    )

    if row:
        session.delete(row)
        return "💔 Removed " + venue.name + " from your favourites."

    session.add(Favourite(telegram_id=chat.telegram_id, venue_id=venue.id))
    return "❤️ Saved " + venue.name + "! Type my favourites to see all your saved places."


def favourites_message(session, chat):

    rows = session.query(Favourite).filter(Favourite.telegram_id == chat.telegram_id).all()
    venues = [session.get(Venue, row.venue_id) for row in rows]
    venues = [v for v in venues if v is not None]

    if len(venues) == 0:
        return "You have no favourites yet. Open a venue and tap ❤️ Save."

    return venue_list_message(venues, "❤️ YOUR FAVOURITES — live")


# Secret bars

def secrets_message(session, chat):

    secrets = session.query(Venue).filter(Venue.is_secret.is_(True)).order_by(Venue.id).all()
    found = unlocked_ids(session, chat)

    lines = ["🤫 SECRET BARS OF BAKU",
             "Some bars don't want to be found. Solve the clue and type the bar's name to unlock it.",
             ""]

    for number, venue in enumerate(secrets, start=1):
        if venue.id in found:
            lines.append(str(number) + ". 🔓 " + venue.name + " (" + venue.location + ") — unlocked")
        else:
            lines.append(str(number) + ". 🔒 " + (venue.clue or "???"))
        lines.append("")

    return "\n".join(lines).strip()


def unlock_secret(session, chat, venue):
    """Remember that this user found the secret bar. True if it is new."""

    if chat is None or venue.id in unlocked_ids(session, chat):
        return False

    session.add(UnlockedSecret(telegram_id=chat.telegram_id, venue_id=venue.id))
    session.flush()
    return True


# Booking conversation (same steps as main.py, one message at a time)

def get_chat(session, telegram_id):
    """The saved conversation for this Telegram user (created if new)."""

    if not telegram_id:
        return None

    chat = (
        session.query(BookingSession)
        .filter(BookingSession.telegram_id == str(telegram_id))
        .first()
    )

    if chat is None:
        chat = BookingSession(telegram_id=str(telegram_id))
        session.add(chat)

    chat.updated_at = datetime.now()
    return chat


def reset_booking(chat):
    chat.step = None
    chat.guests = None
    chat.table_number = None
    chat.sponsor_id = None
    chat.bottles = None


def chosen_bottles(session, chat):
    """'4,4,7' -> [(MenuItem 4, 2), (MenuItem 7, 1)]"""

    if not chat.bottles:
        return []

    counts = {}
    for item_id in chat.bottles.split(","):
        counts[int(item_id)] = counts.get(int(item_id), 0) + 1

    result = []
    for item_id, quantity in counts.items():
        item = session.get(MenuItem, item_id)
        if item:
            result.append((item, quantity))
    return result


def booking_offer(session, venue, table=None, preferred=None):
    """Prefer a selected offer. Automatic offers never include private flash deals."""
    def eligible(offer):
        return (offer is not None and offer.venue_id == venue.id and not offer_expired(offer)
                and (table is None or table.is_vip or "vip" not in (offer.offer or "").lower()))

    if eligible(preferred):
        return preferred
    offers = regular_sponsors(session).filter(Sponsor.venue_id == venue.id)
    return max((offer for offer in offers if eligible(offer)),
               key=lambda offer: (offer.discount_percent or 0, -offer.id), default=None)


def saved_offer_line(reservation):
    """Receipts use the agreed discount, even after the campaign changes."""
    if not reservation.promo_code:
        return ""
    label = "✨ Offer " + reservation.promo_code
    if reservation.discount and reservation.table_price:
        percent = 100 * reservation.discount / reservation.table_price
        label += f" (-{percent:g}%): -" + money(reservation.discount)
    return label


def prices(session, chat, venue, table=None):
    """Table (or VIP) price - offer discount + bottles + 3% fee, split per person."""

    base = table_price(venue, table)

    preferred = session.get(Sponsor, chat.sponsor_id) if chat.sponsor_id else None
    sponsor = booking_offer(session, venue, table, preferred)
    percent = (sponsor.discount_percent or 0) if sponsor else 0
    discount = base * percent / 100

    bottles_total = 0
    for item, quantity in chosen_bottles(session, chat):
        bottles_total += item.price * quantity

    subtotal = base - discount + bottles_total
    booking_fee = subtotal * BOOKING_FEE_RATE
    total = subtotal + booking_fee
    guests = chat.guests or 1

    return {
        "table_price": base,
        "discount": discount,
        "percent": percent,
        "promo_code": (sponsor.promo_code or sponsor.campaign) if sponsor else None,
        "offer_text": sponsor.offer if sponsor else None,
        "bottles_total": bottles_total,
        "booking_fee": booking_fee,
        "total": total,
        "per_person": total / guests
    }


def price_lines(session, chat, venue, table=None):

    p = prices(session, chat, venue, table)

    lines = ["Table price: " + money(p["table_price"])]
    if p["discount"] > 0:
        lines.append("✨ Offer " + p["promo_code"] + " (-" + str(p["percent"]) + "%): -" + money(p["discount"]))
    elif p["offer_text"]:
        lines.append("✨ Offer " + p["promo_code"] + ": " + p["offer_text"])
    elif table is not None and not table.is_vip:
        vip_offer = booking_offer(session, venue)
        if vip_offer and "vip" in (vip_offer.offer or "").lower():
            lines.append("ℹ️ " + (vip_offer.promo_code or vip_offer.campaign)
                         + " applies only to VIP tables. Table " + str(table.table_number) + " is standard.")
    for item, quantity in chosen_bottles(session, chat):
        icon = "🍾 " if item.section == "Bottles" else "🍽 "
        lines.append(icon + str(quantity) + " × " + item.name + ": " + money(item.price * quantity))
    lines.append("Booking fee (3%): " + money(p["booking_fee"]))
    lines.append("Total: " + money(p["total"]))
    lines.append("Per person (" + str(chat.guests) + "): " + money(p["per_person"]))
    return lines


def available_tables_text(tables, guests=None):
    """Free tables, only the ones big enough when we know the group size."""

    free = []
    for table in tables:
        if table.status == "Available" and (guests is None or (table.seats or 0) >= guests):
            free.append(("⭐ VIP " if table.is_vip else "") + seats_text(table))

    if len(free) == 0:
        return None

    if guests:
        return "🟢 Free tables for " + str(guests) + ": " + ", ".join(free)
    return "🟢 Free tables: " + ", ".join(free)


def start_booking(session, chat, venue, guests=None, sponsor=None, wanted_table=None):
    """First step: remember the venue (and offer) and ask how many guests."""

    # An offer the user just looked at (offer card / flash deal) for this venue
    if sponsor is None and chat.sponsor_id:
        last = session.get(Sponsor, chat.sponsor_id)
        if last is not None and last.venue_id == venue.id:
            sponsor = last

    reset_booking(chat)
    chat.venue_id = venue.id

    offer_line = ""
    if sponsor is not None and sponsor.venue_id != venue.id:
        other = session.get(Venue, sponsor.venue_id)
        offer_line = ("ℹ️ Code " + (sponsor.promo_code or "") + " is for "
                      + (other.name if other else "another venue") + ", so it isn't applied here.\n")
    elif sponsor is not None and offer_expired(sponsor):
        offer_line = "⏳ Offer " + (sponsor.promo_code or sponsor.campaign) + " has expired, sorry.\n"
    elif sponsor is not None:
        chat.sponsor_id = sponsor.id

    # Keep only explicit preferences on the chat. Re-evaluate automatic deals
    # once the table is known, including when the guest changes tables.
    preview = booking_offer(session, venue, preferred=sponsor)
    if preview:
        code = preview.promo_code or preview.campaign
        scope = " (VIP tables only)" if "vip" in (preview.offer or "").lower() else ""
        offer_line += "✨ Offer " + code + scope + ": " + (preview.offer or "") + "\n"

    tables = free_expired_tables(session, venue)

    if len(tables) == 0:
        return (
            "Table reservations are not available at " + venue.name + " yet.\n"
            + "📞 Call them instead: " + (venue.phone or "no number listed")
        )

    if available_tables_text(tables) is None:
        return (
            "😕 Sorry, every table at " + venue.name + " is taken right now.\n"
            "Check again in a little while - reserved tables free up when their hold ends."
            + similar_with_tables(session, venue)
        )

    chat.table_number = wanted_table   # a table asked for by number, checked after guests

    if guests is not None:
        start = booking_guests(session, chat, venue, guests)
        return (offer_line + "\n" + start) if offer_line else start

    chat.step = "guests"
    biggest = max(t.seats or 0 for t in tables)
    wanted_line = ("🪑 Table " + str(wanted_table) + " noted.\n") if wanted_table else ""

    return (
        "📅 BOOKING — " + venue.name + "\n"
        + offer_line + wanted_line
        + "Table price: " + money(venue.table_price) + " + 3% booking fee\n"
        + "Tables seat up to " + str(biggest) + " people.\n\n"
        + "How many guests? (type a number, or cancel)"
    )


def booking_guests(session, chat, venue, guests):
    """Got the party size: check it fits, show prices and the tables."""

    tables = free_expired_tables(session, venue)
    biggest = max(t.seats or 0 for t in tables)

    if guests < 1:
        chat.step = "guests"
        return "Please enter at least 1 guest, or type cancel."

    if guests > biggest:
        chat.step = "guests"
        return (
            "😅 The biggest table at " + venue.name + " seats " + str(biggest) + ".\n"
            "For " + str(guests) + " people, book more than one table or call the venue"
            + (" (" + venue.phone + ")" if venue.phone else "") + ".\n"
            "How many guests for this table? (or cancel)"
        )

    chat.guests = guests
    chat.step = "table"

    # A table was asked for by number ("pulse table 6"): check it straight away
    wanted = chat.table_number
    chat.table_number = None
    if wanted:
        return ("👥 " + str(guests) + " guest(s) at " + venue.name + "\n\n"
                + booking_table(session, chat, venue, wanted))

    lines = ["👥 " + str(guests) + " guest(s) at " + venue.name, ""]
    lines.extend(tables_lines(venue, tables))

    fits = available_tables_text(tables, guests)
    lines.append("")
    if fits:
        lines.append(fits)
    else:
        lines.append("No free table fits " + str(guests) + " right now - pick one anyway "
                     "and I can tell you when it frees up.")
    lines.append("")
    lines.append("Which table would you like? (type the number, or cancel)")

    return "\n".join(lines)


def booking_table(session, chat, venue, table_number):
    """Got a table number: check it, then go on to bottles - or offer others / the waitlist."""

    tables = free_expired_tables(session, venue)

    chosen = None
    for table in tables:
        if table.table_number == table_number:
            chosen = table

    if chosen is None:
        lines = ["Table " + str(table_number) + " does not exist."]

    elif (chosen.seats or 0) < chat.guests:
        lines = ["🪑 Table " + str(table_number) + " seats " + str(chosen.seats)
                 + " - you're " + str(chat.guests) + "."]

    elif chosen.status == "Available":

        chat.table_number = table_number
        chat.step = "bottles"

        lines = [("⭐ VIP table " if chosen.is_vip else "🟢 Table ") + str(table_number)
                 + " (" + str(chosen.seats) + " seats) is free!", ""]
        lines.extend(price_lines(session, chat, venue, chosen))
        lines.append("")
        lines.append(bottle_question(session, venue))
        return "\n".join(lines)

    else:
        # Taken: offer the waitlist
        if chosen.status == "Occupied":
            first = "🔴 Sorry, table " + str(table_number) + " is occupied."
        else:
            first = "🟡 Sorry, table " + str(table_number) + " is reserved by someone else."
            if chosen.expires_at is not None:
                minutes = int((chosen.expires_at - datetime.now()).total_seconds() // 60) + 1
                first += " Their hold ends in " + str(minutes) + " min."

        chat.table_number = table_number
        chat.step = "waitlist"

        free_text = available_tables_text(tables, chat.guests)
        return "\n".join([
            first,
            "🔔 Want me to message you if it frees up? (yes / no)",
            (free_text + " - or type one of those numbers.") if free_text else "No other table fits right now."
        ])

    # Offer the other tables
    free_text = available_tables_text(tables, chat.guests)

    if free_text is None:
        reset_booking(chat)
        lines.append("No free table fits your group right now. Please try again later.")
    else:
        lines.append(free_text)
        lines.append("Pick another table number, or type cancel.")

    return "\n".join(lines)


def booking_waitlist(session, chat, venue, lowered):
    """After a taken table: yes = waitlist, no = pick another, a number = that table."""

    if lowered.isdecimal():
        chat.step = "table"
        return booking_table(session, chat, venue, int(lowered))

    table = (
        session.query(Table)
        .filter(Table.venue_id == venue.id, Table.table_number == chat.table_number)
        .first()
    )

    if lowered in YES_WORDS and table is not None:
        session.add(Waitlist(telegram_id=chat.telegram_id, venue_id=venue.id,
                             table_id=table.id, created_at=datetime.now(), notified=False))
        message = ("🔔 Done! I'll message you when table " + str(table.table_number)
                   + " at " + venue.name + " is free.")
    else:
        message = "OK, no alert."

    chat.step = "table"
    chat.table_number = None

    free_text = available_tables_text(free_expired_tables(session, venue), chat.guests)
    if free_text:
        return message + "\n" + free_text + "\nPick another table number, or type cancel."

    reset_booking(chat)
    return message + "\nNo other table fits right now."


def orderable_items(session, venue):
    """What can be pre-ordered with a table: bottles first, then food."""
    items = menu_items(session, venue)
    return ([i for i in items if i.section == "Bottles"]
            + [i for i in items if i.section == "Food"])


def bottles(session, venue):
    return orderable_items(session, venue)


def order_question(session, venue):

    items = orderable_items(session, venue)
    if len(items) == 0:
        return "Type skip to continue."

    lines = ["🍾🍽 Pre-order bottles or food? (added to the bill)"]
    section = None
    for number, item in enumerate(items, start=1):
        if item.section != section:
            section = item.section
            lines.append(("🍾 " if section == "Bottles" else "🍽 ") + section.upper())
        lines.append(str(number) + ". " + item.name + " — " + money(item.price))
    lines.append("Type numbers or names, e.g. 1 vodka 2 sushi — or skip.")
    lines.append("You can add or remove things any time before you confirm.")
    return "\n".join(lines)


def bottle_question(session, venue):
    return order_question(session, venue)


IGNORED_BOTTLE_WORDS = ["bottle", "bottles", "of", "please", "x", "and", "the", "a", "an",
                        "add", "also", "plus", "with", "some", "pre", "order", "preorder", "i", "want", "we",
                        "didnt", "didn", "t", "remember", "forgot", "too", "more"]


def bottle_words(item):
    """Words that name an item: 'Single malt whisky' -> ['single', 'malt', 'whisky', 'whiskey']"""
    words = [w for w in re.findall(r"[a-z]+", item.name.lower()) if len(w) >= 3]
    if "whisky" in words:
        words.append("whiskey")
    if "sliders" in words:
        words.append("slider")
    return words


def parse_bottles(text, items):
    """
    '1,1,3' -> list positions 1, 1 and 3
    'vodka' / 'one vodka' / '1 vodka 2 sushi' / 'vodka and champagne' -> by name, with amounts
    Returns (list of MenuItem ids, list of words it didn't know, error message or None).
    Whatever it understands is kept, even if one part is unknown.
    """

    picked = []
    unknown = []
    chunks = re.split(r",|\band\b|&|\+|(?<=[a-z])\s+(?=\d)", text.lower())

    for chunk in chunks:
        words = [w for w in re.findall(r"[a-z]+|\d+", chunk) if w not in IGNORED_BOTTLE_WORDS]
        if not words:
            continue

        names = [w for w in words if not w.isdigit() and w not in NUMBER_WORDS]
        numbers = [int(w) if w.isdigit() else NUMBER_WORDS[w] for w in words
                   if w.isdigit() or w in NUMBER_WORDS]

        if not names:
            # just list numbers: "1 3" -> items 1 and 3
            for number in numbers:
                if number < 1 or number > len(items):
                    unknown.append("number " + str(number))
                else:
                    picked.append(items[number - 1].id)
            continue

        # a name: find the item sharing the most words with it
        best, best_score = None, 0
        for item in items:
            score = len(set(names) & set(bottle_words(item)))
            if score > best_score:
                best, best_score = item, score

        if best is None:
            unknown.append(" ".join(names))
            continue

        # Two items match equally well ("wine": red wine / sparkling wine) -> ask which one
        tied = [i for i in items if len(set(names) & set(bottle_words(i))) == best_score]
        if len(tied) > 1:
            unknown.append("?" + " or ".join(i.name.lower() for i in tied))
            continue

        quantity = numbers[0] if numbers else 1
        picked += [best.id] * quantity

    if len(picked) > 15:
        counts = {}
        for item_id in picked:
            counts[item_id] = counts.get(item_id, 0) + 1
        names = {i.id: short_item_name(i) for i in items}
        asked = ", ".join(str(q) + " " + names.get(i, "items") for i, q in counts.items())
        # A version that fits: trim the biggest amount first
        fit = dict(counts)
        while sum(fit.values()) > 15:
            biggest = max(fit, key=fit.get)
            fit[biggest] -= 1
        suggestion = ", ".join(str(q) + " " + names.get(i, "items") for i, q in fit.items() if q > 0)
        return [], unknown, ("That's a lot! " + asked + " = " + str(len(picked)) + " items - you can pre-order up to 15, "
                             "the rest you can order at the venue.\n"
                             "Nothing was added yet. Try e.g. " + suggestion + ".")
    if len(picked) == 0 and not unknown:
        return [], unknown, "Type numbers like 1 or 1,1,3, or names like 1 vodka 2 sushi — or skip."
    return picked, unknown, None


def unknown_note(unknown):
    if not unknown:
        return ""
    lines = []
    which = [u[1:] for u in unknown if u.startswith("?")]
    missing = [u for u in unknown if not u.startswith("?")]
    if missing:
        lines.append("ℹ️ I couldn't find " + ", ".join('"' + u + '"' for u in missing)
                     + " on the menu, so I left it out.")
    for choice in which:
        lines.append("🤔 Which one - " + choice + "? Type the full name.")
    return "\n".join(lines) + "\n\n"


def similar_with_tables(session, venue):
    """'Try instead': up to 3 places of the same kind that still have a free table."""
    options = []
    for other in public_venues(session).filter(Venue.category == venue.category, Venue.id != venue.id).all():
        free = [t for t in free_expired_tables(session, other) if t.status == "Available"]
        if free:
            stats = venue_stats(other)
            options.append((stats["occupancy"], other, stats, len(free)))
    if not options:
        return ""
    options.sort(key=lambda o: o[0], reverse=True)   # liveliest first
    lines = ["", "", "👉 Similar places with a free table:"]
    for occupancy, other, stats, free in options[:3]:
        lines.append(status_emoji(stats["status"]) + " " + other.name + " - " + str(stats["occupancy"]) + "% full · "
                     + str(free) + " free table" + ("s" if free != 1 else "") + " · book " + other.name.lower())
    return "\n".join(lines)


def venue_detail(session, chat, lowered):
    """Short questions about the venue you just looked at: 'ratio', 'price', 'check availability'."""
    if not chat or not chat.venue_id or len(lowered.split()) > 4:
        return None
    venue = session.get(Venue, chat.venue_id)
    if venue is None:
        return None
    words = set(re.findall(r"[a-z]+", lowered))
    stats = venue_stats(venue)

    if words & {"ratio", "gender", "girls", "guys", "women", "men", "mix", "crowd"}:
        return ("👥 " + venue.name + " right now: 👩 " + str(stats["female_ratio"]) + "% women · 👨 "
                + str(stats["male_ratio"]) + "% men\n" + status_emoji(stats["status"]) + " " + str(stats["occupancy"])
                + "% full · " + str(stats["available"]) + " free places")

    if words & {"price", "prices", "cost", "costs", "much", "expensive", "cheap"}:
        tables = free_expired_tables(session, venue)
        vip = [t for t in tables if t.is_vip and t.price]
        lines = ["💳 " + venue.name + " table price: " + money(venue.table_price) + " + 3% booking fee"]
        if vip:
            lines.append("⭐ VIP tables: " + money(vip[0].price))
        lines.append("🍸 Type menu for drinks and food prices, or book to reserve.")
        return "\n".join(lines)

    if words & {"availability", "avaliability", "availabilty", "available", "free", "tables", "table", "seats", "space", "room"}:
        tables = free_expired_tables(session, venue)
        if not tables:
            return "Table reservations are not available at " + venue.name + " yet."
        return "\n".join([venue.name + " right now:", ""] + tables_lines(venue, tables)
                          + ["", "📅 Type book to reserve one."])

    if words & {"phone", "call", "number", "contact"}:
        return "📞 " + venue.name + ": " + (venue.phone or "no number listed")
    return None


def free_tables_for_booking(session, telegram_id):
    """'change table' with no number: show which tables the latest booking could move to."""
    active = active_reservations(session, telegram_id)
    if not active:
        return "You have no active booking to change. Type my bookings to check."
    r = active[0]
    venue = session.get(Venue, r.venue_id)
    current = session.get(Table, r.table_id)
    free = [t for t in free_expired_tables(session, venue)
            if t.status == "Available" and (t.seats or 0) >= r.guests and t.id != r.table_id]
    if not free:
        return "No other free table fits your group of " + str(r.guests) + " at " + venue.name + " right now."
    return ("🔁 Booking #" + str(r.id) + " at " + venue.name + " is at table "
            + str(current.table_number if current else "?") + ".\n🟢 Free for " + str(r.guests) + ": "
            + ", ".join(("⭐ VIP " if t.is_vip else "") + str(t.table_number) + " (" + str(t.seats) + " seats)" for t in free)
            + "\nType change to table " + str(free[0].table_number) + " (or another number).")


def change_order(session, chat, venue, lowered):
    """'add sushi', 'add 2 vodka', 'remove champagne' - works at any booking step."""

    items = orderable_items(session, venue)
    removing = re.match(r"(remove|delete|take off|no more|without|minus|cancel the|drop)\b", lowered) is not None
    text = re.sub(r"^(add|remove|delete|take off|no more|without|minus|cancel the|drop)\b", " ", lowered)

    picked, unknown, error = parse_bottles(text, items)
    if error:
        return unknown_note(unknown) + error

    current = chat.bottles.split(",") if chat.bottles else []

    done = []
    missing = []
    for item_id in picked:
        item = session.get(MenuItem, item_id)
        if removing:
            if str(item_id) in current:
                current.remove(str(item_id))
                done.append("➖ " + item.name)
            elif item.name not in missing:
                missing.append(item.name)
        else:
            current.append(str(item_id))
            done.append("➕ " + item.name)

    chat.bottles = ",".join(current) if current else None

    if not done:
        if missing:
            return unknown_note(unknown) + "There's no " + " or ".join(missing) + " on your order, so nothing changed."
        return unknown_note(unknown) + "Nothing changed on your order."

    # Short bill so far
    lines = [unknown_note(unknown).strip()] if unknown else []
    lines.append("✅ " + ", ".join(done))
    order = chosen_bottles(session, chat)
    if order:
        lines.append("🧾 Your order: " + ", ".join(str(q) + " × " + i.name for i, q in order)
                     + " = " + money(sum(i.price * q for i, q in order)))
    else:
        lines.append("🧾 Your order is empty.")
    return "\n".join(lines)


def short_item_name(item):
    """'Single malt whisky' -> 'whisky', 'Sushi platter' -> 'sushi'"""
    words = [w for w in re.findall(r"[a-z]+", item.name.lower()) if len(w) >= 3]
    if not words:
        return item.name.lower()
    return words[-1] if item.section == "Bottles" else words[0]


def change_hint(session, chat, venue, table):
    """'You can still change things: ...' with examples that fit this booking."""
    ideas = []
    more = (chat.guests or 1) + 1
    if table is not None and more <= (table.seats or more):
        ideas.append(str(more) + " people")
    ordered = chosen_bottles(session, chat)
    ordered_ids = {item.id for item, quantity in ordered}
    menu = orderable_items(session, venue)

    def name(item):   # short, but never ambiguous: two wines -> 'red wine' / 'white wine'
        short = short_item_name(item)
        if sum(1 for other in menu if short_item_name(other) == short) > 1:
            return item.name.lower()
        return short

    others = [i for i in menu if i.id not in ordered_ids]
    if others:
        ideas.append("add " + name(others[0]))
    if ordered:
        ideas.append("remove " + name(ordered[0][0]))
    other_tables = [t for t in free_expired_tables(session, venue)
                    if t.status == "Available" and (t.seats or 0) >= (chat.guests or 1)
                    and (table is None or t.table_number != table.table_number)]
    if other_tables:
        ideas.append("table " + str(other_tables[0].table_number))
    if not ideas:
        return ""
    return "You can still change things: " + " · ".join(ideas)


def booking_summary(session, chat, venue, table):

    chat.step = "confirm"

    lines = ["🧾 BOOKING SUMMARY",
             "Venue: " + venue.name,
             "Table: " + ("⭐ VIP " if table.is_vip else "") + str(table.table_number)
             + " (" + str(table.seats) + " seats)",
             "Guests: " + str(chat.guests), ""]
    lines.extend(price_lines(session, chat, venue, table))
    dress = ft.dress_line(session, venue)
    if dress:
        lines.append("")
        lines.append(dress)
    lines.append("")
    lines.append("Are you sure you want to book? (yes / no)")
    lines.append(change_hint(session, chat, venue, table))
    return "\n".join(lines)


def booking_bottles(session, chat, venue, lowered):
    """Got the food/bottle choice: add it to the order and show the final summary."""

    items = orderable_items(session, venue)
    table = (
        session.query(Table)
        .filter(Table.venue_id == venue.id, Table.table_number == chat.table_number)
        .first()
    )

    note = ""
    if lowered in BOTTLES_DONE_WORDS or len(items) == 0:
        pass   # keep anything already added with "add ..."
    else:
        picked, unknown, error = parse_bottles(lowered, items)
        if error:
            return unknown_note(unknown) + error
        if not picked:
            return unknown_note(unknown) + "Type numbers or names from the list, or skip."
        current = chat.bottles.split(",") if chat.bottles else []
        chat.bottles = ",".join(current + [str(i) for i in picked])
        note = unknown_note(unknown)

    return note + booking_summary(session, chat, venue, table)


def booking_change_guests(session, chat, venue, guests):
    """At the yes/no step: '6 people' changes the group size."""

    table = (
        session.query(Table)
        .filter(Table.venue_id == venue.id, Table.table_number == chat.table_number)
        .first()
    )

    if guests < 1:
        return "Please enter at least 1 guest."

    if table is not None and (table.seats or 0) >= guests:
        chat.guests = guests
        return "👥 Updated to " + str(guests) + " guests.\n\n" + booking_summary(session, chat, venue, table)

    # Doesn't fit this table any more: choose again (bottles are kept)
    bottles_kept = chat.bottles
    old = table.table_number if table else "?"
    old_seats = table.seats if table else "?"
    message = booking_guests(session, chat, venue, guests)
    chat.bottles = bottles_kept
    if chat.step == "table":
        return ("🪑 Table " + str(old) + " seats " + str(old_seats)
                + ", so let's pick a bigger one.\n\n" + message)
    return message


def switch_table_in_booking(session, chat, venue, table_number):
    """Mid-booking table change: check it's free and big enough, keep guests and order."""
    tables = free_expired_tables(session, venue)
    chosen = next((t for t in tables if t.table_number == table_number), None)
    free_text = available_tables_text(tables, chat.guests) or "No other table fits right now."
    stay = "\nYour table stays " + str(chat.table_number) + "."
    if chat.step == "confirm":
        stay += " Type another table number to switch, or yes to confirm your current table."

    if chosen is None:
        return "Table " + str(table_number) + " does not exist.\n" + free_text + stay
    if chosen.table_number == chat.table_number:
        return "You already have table " + str(table_number) + ".\n\n" + current_question(session, chat, venue)
    if (chosen.seats or 0) < chat.guests:
        return ("🪑 Table " + str(table_number) + " seats " + str(chosen.seats) + " - you're "
                + str(chat.guests) + ".\n" + free_text + stay)
    if chosen.status != "Available":
        return ("😕 Table " + str(table_number) + " is " + chosen.status.lower() + ".\n" + free_text + stay)

    chat.table_number = table_number
    if chat.step == "confirm" or chosen_bottles(session, chat):
        return ("🔁 Switched to " + ("⭐ VIP " if chosen.is_vip else "") + "table " + str(table_number)
                + " - your order stays.\n\n" + booking_summary(session, chat, venue, chosen))
    return booking_table(session, chat, venue, table_number)


def booking_confirm(session, chat, venue, answer, name):
    """yes -> hold the table for 2 hours and save the reservation."""

    if answer in NO_WORDS:
        reset_booking(chat)
        return "😢 No problem, nothing was booked. Maybe next time!"

    if answer not in YES_WORDS:
        return "Please answer yes or no."

    table = (
        session.query(Table)
        .filter(Table.venue_id == venue.id, Table.table_number == chat.table_number)
        .first()
    )

    # Someone else may have taken it in the meantime
    if table is None or table.status != "Available":
        chat.step = "table"
        return (
            "😕 Sorry, table " + str(chat.table_number) + " was just taken.\n"
            + (available_tables_text(free_expired_tables(session, venue), chat.guests)
               or "No free table fits right now.")
            + "\nPick another table number, or type cancel."
        )

    p = prices(session, chat, venue, table)
    now = datetime.now()
    deadline = now + timedelta(hours=HOLD_HOURS)

    table.status = "Reserved"
    table.expires_at = deadline

    reservation = Reservation(
        venue_id=venue.id,
        table_id=table.id,
        customer_name=name or "Telegram guest",
        telegram_id=chat.telegram_id,
        guests=chat.guests,
        table_price=p["table_price"],
        booking_fee=p["booking_fee"],
        total_price=p["total"],
        status="Pending payment",
        created_at=now,
        expires_at=deadline,
        promo_code=p["promo_code"],
        discount=p["discount"],
        bottles_total=p["bottles_total"]
    )
    session.add(reservation)
    session.flush()  # gives the reservation its id

    for item, quantity in chosen_bottles(session, chat):
        session.add(ReservationItem(reservation_id=reservation.id, menu_item_id=item.id,
                                    quantity=quantity, price=item.price))

    lines = [
        "✅ TEMPORARY RESERVATION #" + str(reservation.id),
        "Venue: " + venue.name,
        "Table: " + ("⭐ VIP " if table.is_vip else "") + str(table.table_number),
        "Guests: " + str(chat.guests),
        "Total: " + money(p["total"]) + " (" + money(p["per_person"]) + " per person)",
        "Status: Pending payment"
    ]

    if p["discount"] > 0:
        lines.append(saved_offer_line(reservation))
    elif p["offer_text"]:
        lines.append(saved_offer_line(reservation) + ": " + p["offer_text"] + " - show it at the door")

    order = chosen_bottles(session, chat)
    if order:
        lines.append("🧾 Pre-ordered: " + ", ".join(str(q) + " × " + i.name for i, q in order))

    dress = ft.dress_line(session, venue)
    if dress:
        lines.append(dress)

    if venue.is_secret and venue.password:
        lines.append("")
        lines.append("🔑 Door password: \"" + venue.password + "\"")
        lines.append("Whisper it at the door. Don't share it!")

    lines += [
        "",
        "🟡 Your table is held for " + str(HOLD_HOURS) + " hours,",
        "until " + deadline.strftime("%H:%M on %d/%m/%Y") + ". I'll remind you 30 min before.",
        "",
        "🔒 LOCK IN YOUR PLACE: tap 💳 Pay now, or type pay " + str(reservation.id) + ".",
        "📤 Splitting with friends? Tap Split the bill.",
        "",
        "Demo reservation - no actual payment required."
    ]

    reset_booking(chat)
    set_extra_buttons(chat, "💳 Pay now (demo)", "pay " + str(reservation.id),
                      "📤 Split the bill", "split " + str(reservation.id))
    return "\n".join(lines)


def continue_booking(session, chat, text, name):
    """The user is in the middle of a booking: handle their answer."""

    lowered = text.strip().lower()

    # Cancelling an existing booking (asked by start_cancel)
    if chat.step == "cancel_confirm":
        reservation_id = chat.guests   # the booking we asked about
        reset_booking(chat)
        move = re.search(r"table\s*#?(\d+)", lowered)
        if move:   # "table 4" - they want to change the table, not cancel
            return change_table(session, chat.telegram_id, int(move.group(1)), reservation_id)
        if re.search(r"\d", lowered):   # booking numbers instead of yes/no
            return cancel_several(session, chat.telegram_id, [int(n) for n in re.findall(r"\d+", lowered)])
        if lowered in YES_WORDS:
            return cancel_reservation(session, chat.telegram_id, reservation_id)
        return "😌 Phew! Booking #" + str(reservation_id) + " stays as it is."

    if chat.step == "cancel_pick":
        reset_booking(chat)
        if "all" in lowered.split():
            return cancel_all(session, chat.telegram_id)
        return cancel_several(session, chat.telegram_id, [int(n) for n in re.findall(r"\d+", lowered)])

    venue = session.get(Venue, chat.venue_id) if chat.venue_id else None

    if venue is None:
        reset_booking(chat)
        return "Something went wrong with that booking. Type a venue name to start again."

    lowered = text.strip().lower()

    if chat.step == "guests":
        guests = first_number(lowered)
        if guests is None:
            return "Please enter how many guests (e.g. 4), or type cancel."
        return booking_guests(session, chat, venue, guests)

    if chat.step == "table" and is_people_answer(lowered) and not lowered.isdecimal():
        return booking_guests(session, chat, venue, first_number(lowered))   # "6 people" = new group size

    if chat.step == "table" and has_word(lowered, ["vip"]):
        return booking_vip(session, chat, venue)

    if chat.step == "table":
        table_number = first_number(lowered)
        if table_number is None:
            return "Please type a table number (e.g. 2), or type cancel."
        return booking_table(session, chat, venue, table_number)

    if chat.step == "waitlist":
        return booking_waitlist(session, chat, venue, lowered)

    # "table 2" / "change to table 2" after the table was picked: switch table, keep the order
    switch = re.fullmatch(r"(?:change (?:it )?to |switch to |move to |make it |use |try )?(?:vip )?table\s*#?(\d+)", lowered)
    if chat.step in ["bottles", "confirm"] and switch:
        return switch_table_in_booking(session, chat, venue, int(switch.group(1)))
    if chat.step == "waitlist" and switch:   # "table 3" instead of yes/no = pick that table
        return booking_table(session, chat, venue, int(switch.group(1)))

    if chat.step == "bottles":
        return booking_bottles(session, chat, venue, lowered)

    if chat.step == "confirm":
        # The alternatives after a failed switch invite a bare table number.
        # Earlier, at the pre-order step, bare numbers still select menu items.
        if lowered.isdecimal() and len(lowered) <= 9:
            return switch_table_in_booking(session, chat, venue, int(lowered))
        if is_people_answer(lowered) and not lowered.isdecimal():
            return booking_change_guests(session, chat, venue, first_number(lowered))
        if lowered not in YES_WORDS + NO_WORDS and mentions_menu_item(session, venue, lowered):
            return change_order(session, chat, venue, lowered) + "\n\n" + current_summary(session, chat, venue)
        return booking_confirm(session, chat, venue, lowered, name)

    reset_booking(chat)
    return HELP_TEXT


def is_booking_answer(session, chat, lowered):
    """Does this message answer the booking question we just asked?"""

    # "table 2" / "change to table 2" after a table was chosen = switch table, stay in the booking
    if chat.step in ["waitlist", "bottles", "confirm"] and re.fullmatch(
            r"(?:change (?:it )?to |switch to |move to |make it |use |try )?(?:vip )?table\s*#?\d+", lowered):
        return True

    # A plain number: "4", "4 people", "six" (not "room 9" - that's a bar's name)
    if chat.step == "guests":
        return is_people_answer(lowered)

    if chat.step == "table":
        return (re.fullmatch(r"(table\s*)?(number\s*)?#?\d+", lowered) is not None
                or (is_people_answer(lowered) and not lowered.isdecimal())
                or re.fullmatch(r"(the\s+)?(a\s+)?vip(\s+table)?(\s+please)?", lowered) is not None)

    if chat.step == "waitlist":
        return lowered in YES_WORDS or lowered in NO_WORDS or lowered.isdecimal()

    if chat.step == "bottles":
        if lowered in BOTTLES_DONE_WORDS:
            return True
        venue = session.get(Venue, chat.venue_id) if chat.venue_id else None
        known = set()
        for item in (bottles(session, venue) if venue else []):
            known.update(bottle_words(item))
        words = re.findall(r"[a-z]+", lowered)
        leftover = [w for w in words if w not in known and w not in NUMBER_WORDS
                    and w not in IGNORED_BOTTLE_WORDS]
        # only numbers and bottle names (one unknown word is allowed, e.g. a typo)
        has_something = bool(re.search(r"\d", lowered)) or any(w in known or w in NUMBER_WORDS for w in words)
        return has_something and len(leftover) <= 1

    if chat.step == "confirm":
        venue = session.get(Venue, chat.venue_id) if chat.venue_id else None
        return (lowered in YES_WORDS or lowered in NO_WORDS or lowered.isdecimal()
                or is_people_answer(lowered)
                or (venue is not None and mentions_menu_item(session, venue, lowered)))

    if chat.step == "cancel_confirm":
        return (lowered in YES_WORDS or lowered in NO_WORDS or re.search(r"table\s*#?\d+", lowered) is not None
                or re.fullmatch(r"(#?\d+[\s,and&]*)+", lowered) is not None)

    if chat.step == "cancel_pick":
        return re.fullmatch(r"(#?\d+[\s,and&]*)+", lowered) is not None or lowered in ["all", "all of them", "both"]

    return False


BOOKING_STEPS = ["guests", "table", "waitlist", "bottles", "confirm"]


def mentions_menu_item(session, venue, lowered):
    """Does the message name something from this venue's food or bottle list?"""
    words = set(re.findall(r"[a-z]+", lowered))
    for item in orderable_items(session, venue):
        if words & set(w for w in bottle_words(item) if w not in ["house", "premium", "single"]):
            return True
    return False


def current_summary(session, chat, venue):
    table = (
        session.query(Table)
        .filter(Table.venue_id == venue.id, Table.table_number == chat.table_number)
        .first()
    )
    return booking_summary(session, chat, venue, table) if table else ""


def current_question(session, chat, venue):
    """Ask the booking question again after an 'add' / 'remove'."""
    if chat.step == "guests":
        return "How many guests? (type a number, or cancel)"
    if chat.step in ["table", "waitlist"]:
        return "Which table would you like? (type the number, or cancel)"
    if chat.step == "bottles":
        return "Anything else to pre-order? Type it, or skip."
    if chat.step == "confirm":
        return current_summary(session, chat, venue)
    return ""


def booking_vip(session, chat, venue):
    """'vip' at the table step: the free VIP table, if there is one."""
    tables = free_expired_tables(session, venue)
    vip = [t for t in tables if t.is_vip]
    if not vip:
        return "There are no VIP tables at " + venue.name + ". Pick a table number, or type cancel."
    free = [t for t in vip if t.status == "Available" and (t.seats or 0) >= (chat.guests or 1)]
    if free:
        return booking_table(session, chat, venue, free[0].table_number)
    return booking_table(session, chat, venue, vip[0].table_number)   # taken -> offers the waitlist


# Two buttons under a message (pay / split, or a poll), picked up by bot_reply

def set_extra_buttons(chat, b1_text, b1_data, b2_text, b2_data):
    if chat is not None:
        chat._two_buttons = {"b1_text": b1_text, "b1_data": b1_data,
                             "b2_text": b2_text, "b2_data": b2_data}


# My bookings

def history_message(session, chat, show_all=False):
    """Places you've been to (bookings that are done) + your score and everyone's score."""
    done_before = datetime.now() - timedelta(hours=RATING_AFTER_HOURS)
    visits = (
        session.query(Reservation)
        .filter(Reservation.telegram_id == str(chat.telegram_id),
                Reservation.status.in_(["Pending payment", "Paid", "Confirmed", "Completed"]),
                Reservation.created_at <= done_before)
        .order_by(Reservation.created_at.desc())
        .all()
    )
    if len(visits) == 0:
        return ("🕰 No past nights yet.\nYour visits show up here a few hours after a booking, "
                "with how you rated them. Type my bookings for upcoming ones.")

    shown = visits if show_all else visits[:3]
    lines = ["🕰 YOUR PAST NIGHTS" + ("" if show_all else " (last 3)"), ""]
    unrated = None
    for r in shown:
        venue = session.get(Venue, r.venue_id)
        if venue is None:
            continue
        mine = (session.query(ft.Rating)
                .filter(ft.Rating.telegram_id == str(chat.telegram_id), ft.Rating.venue_id == venue.id)
                .first())
        average, count = ft.rating_summary(session, venue)
        event = (session.query(Event).filter(Event.venue_id == venue.id,
                                             Event.date == r.created_at.strftime("%Y-%m-%d"))
                 .first()) if r.created_at else None
        lines.append(("🎉 " + event.name + " @ " if event else "📍 ") + venue.name
                     + " · " + r.created_at.strftime("%d %b"))
        lines.append("   You: " + (str(mine.stars) + "/5 " + "⭐" * mine.stars if mine else "not rated yet")
                     + "  ·  Everyone: " + (f"{average:g}" + "/5 (" + str(count) + ")" if count else "-"))
        if mine is None and unrated is None:
            unrated = (r, venue)
    if not show_all and len(visits) > 3:
        lines.append("")
        lines.append("Type history all to see all " + str(len(visits)) + ".")
    if unrated:
        chat._rating = ft.rating_buttons("How was " + unrated[1].name + "? Tap to rate:",
                                         "stars " + str(unrated[0].id))
    return "\n".join(lines)


def my_bookings_message(session, telegram_id):

    reservations = (
        session.query(Reservation)
        .filter(Reservation.telegram_id == str(telegram_id))
        .order_by(Reservation.id.desc())
        .limit(5)
        .all()
    )

    if len(reservations) == 0:
        return "You have no bookings yet. Type book and a venue name to make one."

    lines = ["📋 YOUR BOOKINGS"]

    for r in reservations:

        venue = session.get(Venue, r.venue_id)
        table = session.get(Table, r.table_id)

        status = r.status
        if status == "Pending payment" and r.expires_at and r.expires_at <= datetime.now():
            status = "Expired"

        lines.append("")
        lines.append("#" + str(r.id) + " · " + (venue.name if venue else "?")
                     + " · " + ("⭐ VIP " if table and table.is_vip else "")
                     + "Table " + str(table.table_number if table else "?"))
        lines.append("👥 " + str(r.guests) + " guests · " + money(r.total_price))
        if r.bottles_total:
            lines.append("🍾🍽 Pre-ordered: " + money(r.bottles_total))
        if r.promo_code:
            lines.append("✨ " + r.promo_code + (" saved " + money(r.discount) if r.discount else ""))
        if venue and venue.is_secret and status in ["Pending payment", "Paid"]:
            lines.append("🔑 Password: \"" + venue.password + "\"")
        lines.append("Status: " + ("✅ Paid" if status == "Paid" else status))

    lines.append("")
    lines.append("pay + number to pay · split + number to share · cancel to cancel")
    lines.append("🕰 Type history for places you've been and your ratings.")
    return "\n".join(lines)


def find_my_booking(session, chat, lowered, statuses):
    """The booking a 'pay' / 'split' message is about: its number, or your latest one."""
    number = re.search(r"\d+", lowered)
    if number:
        r = session.get(Reservation, int(number.group()))
        if r is None or r.telegram_id != chat.telegram_id:
            return None
        return r
    for r in active_reservations(session, chat.telegram_id):
        if r.status in statuses:
            return r
    return None


def pay_booking(session, chat, lowered):
    """'pay', 'pay 4', 'lock in my place' (demo payment - nothing is charged)."""

    r = find_my_booking(session, chat, lowered, ["Pending payment"])
    if r is None:
        return "You have no booking waiting for payment. Type my bookings to check."
    if r.status == "Paid":
        return "✅ Booking #" + str(r.id) + " is already paid."
    if r.status == "Cancelled":
        return "Booking #" + str(r.id) + " was cancelled."
    if r.expires_at and r.expires_at <= datetime.now():
        return "⏳ Booking #" + str(r.id) + " expired before payment. Type book to make a new one."

    venue = session.get(Venue, r.venue_id)
    table = session.get(Table, r.table_id)

    r.status = "Paid"
    r.paid_at = datetime.now()
    if table:
        table.status = "Reserved"
        table.expires_at = datetime.now() + timedelta(hours=8)   # yours for the night

    chat._rating = ft.rating_buttons("💬 How smooth was booking and paying? Tap 1-5:",
                                     "feedback " + str(r.id))
    set_extra_buttons(chat, "📤 Split the bill", "split " + str(r.id),
                      "📋 My bookings", "my bookings")
    lines = [
        "✅ PAID (demo) — booking #" + str(r.id),
        "Venue: " + venue.name + " · table " + str(table.table_number if table else "?"),
        "Total: " + money(r.total_price),
        "Your table is locked in for the night. 🎉",
    ]
    if r.promo_code:
        lines.append(saved_offer_line(r))
    if venue.is_secret and venue.password:
        lines.append("🔑 Door password: \"" + venue.password + "\"")
    lines.append("")
    lines.append("Demo payment - no real money was charged.")
    return "\n".join(lines)


def split_booking(session, chat, lowered):
    r = find_my_booking(session, chat, lowered, ["Pending payment", "Paid"])
    if r is None:
        return "You have no booking to split. Type my bookings to check."
    venue = session.get(Venue, r.venue_id)
    table = session.get(Table, r.table_id)
    message = ft.split_message(venue, table, r, ft.dress_line(session, venue))
    return message + ("\n" + saved_offer_line(r) if r.promo_code else "")


def active_reservations(session, telegram_id):
    """Bookings still waiting for payment (not cancelled, not expired)."""
    reservations = (
        session.query(Reservation)
        .filter(Reservation.telegram_id == str(telegram_id),
                Reservation.status.in_(["Pending payment", "Paid"]))
        .order_by(Reservation.id.desc())
        .all()
    )
    return [r for r in reservations
            if r.status == "Paid" or r.expires_at is None or r.expires_at > datetime.now()]


def change_table(session, telegram_id, number, reservation_id=None):
    """'change to table 4': move your latest (or a named) booking to another free table."""

    active = active_reservations(session, telegram_id)
    if reservation_id:
        active = [r for r in active if r.id == reservation_id]
    if not active:
        return "You have no active booking to change. Type my bookings to check."
    r = active[0]
    venue = session.get(Venue, r.venue_id)
    old = session.get(Table, r.table_id)

    if old is not None and old.table_number == number:
        return "Booking #" + str(r.id) + " is already at table " + str(number) + "."

    tables = free_expired_tables(session, venue)
    new = next((t for t in tables if t.table_number == number), None)
    if new is None:
        return "Table " + str(number) + " doesn't exist at " + venue.name + "."
    if new.status != "Available":
        free = [t for t in tables if t.status == "Available" and (t.seats or 0) >= r.guests]
        return ("😕 Table " + str(number) + " at " + venue.name + " is not free.\n"
                + ("🟢 Free for " + str(r.guests) + ": " + ", ".join(
                    ("⭐ VIP " if t.is_vip else "") + str(t.table_number) + " (" + str(t.seats) + " seats)" for t in free)
                   if free else "No other free table fits your group right now."))
    if (new.seats or 0) < r.guests:
        return ("😕 Table " + str(number) + " only seats " + str(new.seats) + " - your booking is for "
                + str(r.guests) + " people.")

    # Swap the tables
    hold_until = old.expires_at if old is not None else r.expires_at
    if old is not None:
        old.status = "Available"
        old.expires_at = None
    new.status = "Reserved"
    new.expires_at = hold_until

    # New price: same offer % and same pre-order, new table price
    old_base = r.table_price or venue.table_price
    percent = (r.discount or 0) / old_base if old_base else 0
    base = table_price(venue, new)
    if r.promo_code and not new.is_vip:
        original = session.query(Sponsor).filter_by(venue_id=venue.id, promo_code=r.promo_code).first()
        if original and "vip" in (original.offer or "").lower():
            replacement = booking_offer(session, venue, new)
            percent = ((replacement.discount_percent or 0) / 100) if replacement else 0
            r.promo_code = (replacement.promo_code or replacement.campaign) if replacement else None
    discount = base * percent
    subtotal = base - discount + (r.bottles_total or 0)
    old_total = r.total_price or 0
    r.table_id = new.id
    r.table_price = base
    r.discount = discount
    r.booking_fee = subtotal * BOOKING_FEE_RATE
    r.total_price = subtotal + r.booking_fee

    lines = ["🔁 Booking #" + str(r.id) + " moved to " + ("⭐ VIP " if new.is_vip else "") + "table "
             + str(new.table_number) + " (" + str(new.seats) + " seats) at " + venue.name + ".",
             "Total: " + money(r.total_price) + " (" + money(r.total_price / (r.guests or 1)) + " per person)"]
    difference = r.total_price - old_total
    if r.status == "Paid" and abs(difference) >= 0.01:
        lines.append(("💳 Extra " + money(difference) + " charged" if difference > 0
                      else "💸 " + money(-difference) + " refunded") + " (demo).")
    return "\n".join(lines)


def short_booking(session, r):
    venue = session.get(Venue, r.venue_id)
    table = session.get(Table, r.table_id)
    return ("#" + str(r.id) + " · " + (venue.name if venue else "?") + " · table "
            + str(table.table_number if table else "?") + " · " + str(r.guests) + " guests")


def start_cancel(session, chat):
    """'cancel' with no number: one booking -> confirm it, several -> pick one."""

    active = active_reservations(session, chat.telegram_id)

    if len(active) == 0:
        return "You have no active bookings to cancel."

    if len(active) == 1:
        chat.step = "cancel_confirm"
        chat.guests = active[0].id   # remember which booking we're asking about
        return "Cancel " + short_booking(session, active[0]) + "? (yes / no)"

    chat.step = "cancel_pick"
    lines = ["Which booking should I cancel? Type its number (or several, e.g. 1, 3 - or all):"]
    for r in active:
        lines.append(short_booking(session, r))
    return "\n".join(lines)


def cancel_several(session, telegram_id, numbers):
    if not numbers:
        return "Type the booking numbers, e.g. 1, 3 - or all."
    return "\n".join(cancel_reservation(session, telegram_id, n) for n in numbers)


def cancel_all(session, telegram_id):
    active = active_reservations(session, telegram_id)
    if not active:
        return "You have no active bookings to cancel."
    return cancel_several(session, telegram_id, [r.id for r in active])


def cancel_reservation(session, telegram_id, reservation_id):

    r = session.get(Reservation, reservation_id) if reservation_id else None

    if r is None or r.telegram_id != str(telegram_id):
        return "I couldn't find booking #" + str(reservation_id) + " for you. Type my bookings."

    if r.status == "Cancelled":
        return "Booking #" + str(reservation_id) + " is already cancelled."

    was_paid = r.status == "Paid"
    r.status = "Cancelled"

    table = session.get(Table, r.table_id)
    if table and table.status == "Reserved":
        table.status = "Available"
        table.expires_at = None

    venue = session.get(Venue, r.venue_id)
    return ("💔 Booking #" + str(reservation_id) + " at " + (venue.name if venue else "the venue")
            + " cancelled. Maybe next time! 🥲"
            + (" Your payment is refunded (demo)." if was_paid else ""))


# Main function for the Telegram bot

def empty_reply():
    return {
        "found": False,       # True = send with the 4 venue buttons
        "text": "",
        "venue": None,
        "booking_url": None,
        "maps_url": None,
        "buttons": None,      # labels + data for the 4 venue buttons
        "two_buttons": None,  # labels + data for 2 buttons (pay / split)
        "link": None,         # a link button under the message, e.g. Hosting a party?
        "rating": None,       # follow-up message with 5 tap buttons (😡..🤩)
        "app_links": APP_LINKS,  # demo App Store / Google Play buttons on venue cards
        "ad": None            # picture ad to send after the message
    }


REPLY_KINDS = [   # checked on the English text, before any translation
    ("secrets", r"SECRET BARS OF BAKU"),
    ("venue", r"^(🤫 |📍 )"),
    ("table", r"Which table would you like"),
    ("bottles", r"Pre-order bottles or food"),
    ("summary", r"BOOKING SUMMARY"),
    ("reserved", r"TEMPORARY RESERVATION"),
    ("paid", r"PAID \(demo\)"),
    ("cancelled", r"(💔|😢).*(cancelled|maybe next time)"),
    ("search", r"BEST MATCHES|BUSIEST RIGHT NOW|QUIETEST"),
    ("plan", r"YOUR NIGHT PLAN"),
    ("compare", r"⚖️"),
    ("events", r"UPCOMING EVENTS"),
    ("notfound", r"couldn't find that"),
    ("welcome", r"Welcome to Baku Social"),
    ("taste_question", r"What are you into tonight"),
    ("taste", r"your butler's picks"),
]


MAIN_CHOICES = [
    {"text": "🎵 What's my vibe?", "data": "what am i into"},
    {"text": "🔥 Busiest now", "data": "busiest"},
    {"text": "🏙 All venues", "data": "venues"},
    {"text": "🎉 Events", "data": "events"},
    {"text": "🌙 Plan my night", "data": "plan my night for 4"},
    {"text": "📋 My bookings", "data": "my bookings"},
    {"text": "🤫 Secret bars", "data": "secret bars"},
]
GENRE_CHOICES = [{"text": label, "data": "into " + word} for label, word in [
    ("🎤 Rap", "rap"), ("🎧 Techno", "techno"), ("🏠 House", "house"), ("🎷 Jazz", "jazz"),
    ("💃 R&B", "r&b"), ("🥁 Afro", "afro"), ("🪩 Disco", "disco"), ("🌅 Chill", "chill")]]
BOOKING_STEP_NUMBERS = {"guests": 1, "table": 2, "waitlist": 2, "bottles": 3, "confirm": 4}


def reply_choices(session, chat, reply):
    """The buttons for the next step, so the website can be used by tapping alone.
    Returns (choices, step): choices = [{"text", "data"}], step = {"name", "number", "total"} or None."""
    kind = reply.get("kind")
    step = chat.step if chat else None
    venue = session.get(Venue, chat.venue_id) if chat and chat.venue_id else None
    choices = []

    if step in BOOKING_STEP_NUMBERS:
        info = {"name": "Booking" + (" · " + venue.name if venue else ""), "number": BOOKING_STEP_NUMBERS[step], "total": 4}
        if step == "guests":
            choices = [{"text": str(n) + (" person" if n == 1 else " people"), "data": str(n)} for n in [2, 3, 4, 5, 6, 8, 10]]
        elif step == "table" and venue is not None:
            fits = [t for t in free_expired_tables(session, venue) if t.status == "Available" and (t.seats or 0) >= (chat.guests or 1)]
            choices = [{"text": ("⭐ VIP " if t.is_vip else "Table ") + str(t.table_number) + " · " + str(t.seats) + " seats",
                        "data": str(t.table_number)} for t in fits[:8]]
        elif step == "waitlist":
            choices = [{"text": "🔔 Yes, tell me", "data": "yes"}, {"text": "No thanks", "data": "no"}]
        elif step == "bottles" and venue is not None:
            choices = [{"text": "Skip", "data": "skip"}] + [
                {"text": "+ " + i.name + " · " + money(i.price), "data": "1 " + i.name.lower()} for i in orderable_items(session, venue)[:9]]
        elif step == "confirm" and venue is not None:
            choices = [{"text": "✅ Yes, book it", "data": "yes"}] + [
                {"text": "+ " + i.name, "data": "add " + i.name.lower()} for i in orderable_items(session, venue)[:5]] + [
                {"text": "✖ No", "data": "no"}]
        choices.append({"text": "Cancel booking", "data": "cancel"})
        return choices, info

    if step == "cancel_confirm":
        return [{"text": "Yes, cancel it", "data": "yes"}, {"text": "No, keep it", "data": "no"}], None
    if step == "language":
        return [{"text": "English", "data": "1"}, {"text": "Azərbaycan dili", "data": "2"}, {"text": "Русский", "data": "3"}], None

    if kind == "taste_question":
        return GENRE_CHOICES, None
    if kind in ["search", "taste", "plan", "compare"] and chat and chat.last_options:
        picks = [session.get(Venue, int(i)) for i in chat.last_options.split(",") if i]
        choices = [{"text": "📍 " + v.name, "data": v.name} for v in picks if v is not None]
        choices += [{"text": "📅 Book " + v.name, "data": "book " + v.name.lower()} for v in picks[:1] if v is not None]
        if len(picks) >= 2:
            choices.append({"text": "📊 Poll my friends", "data": "poll"})
        return choices, None
    if kind == "venue" and venue is not None:
        return [{"text": "⏰ Best time", "data": "best time " + venue.name.lower()},
                {"text": "🚕 Ride there", "data": "ride to " + venue.name.lower()},
                {"text": "👥 Crowd mix", "data": "ratio"},
                {"text": "🏠 Back to start", "data": "/start"}], None
    if chat and ("YOUR BOOKINGS" in (reply.get("text") or "")):
        for r in active_reservations(session, chat.telegram_id)[:3]:
            v = session.get(Venue, r.venue_id)
            name = v.name if v else "booking"
            if r.status != "Paid":
                choices.append({"text": "💳 Pay #" + str(r.id) + " " + name, "data": "pay " + str(r.id)})
            choices.append({"text": "❌ Cancel #" + str(r.id), "data": "cancel " + str(r.id)})
        choices.append({"text": "🕰 History", "data": "history"})
        return choices, None
    if kind in ["welcome", "notfound", "cancelled", "events", None] or kind == "secrets":
        return MAIN_CHOICES, None
    return choices, None


def reply_kind(reply):
    text = reply.get("text") or ""
    if reply.get("found"):
        return "venue"
    for kind, pattern in REPLY_KINDS:
        if re.search(pattern, text, re.IGNORECASE | re.DOTALL):
            return kind
    return None


def clean_text(text):
    """Lower case, no emoji or stray symbols: '🏠 Home' -> 'home', 'table 7\\' -> 'table 7'."""
    t = (text or "").strip()
    if t == "⚡":
        return "reveal"
    t = t.lower().lstrip("/")
    t = re.sub(r"[^a-z0-9\s,#&+'-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def bot_reply(session, user_text, telegram_id=None, name=None, from_button=False):
    """Returns the text to send, plus the buttons and picture ad for n8n."""

    text = (user_text or "").strip()
    reply = empty_reply()
    chat = get_chat(session, telegram_id)
    language = (chat.language if chat else None) or "en"

    # Typed in Azerbaijani or Russian? Understand it in English first.
    if language != "en" and not from_button and not (chat and chat.step == "language"):
        text = translator.to_english(text)

    lowered = clean_text(text)
    reply["text"] = answer(session, chat, text, lowered, name, reply)
    # Snapshot only the room whose tables are already shown, before translation.
    if str(telegram_id).startswith("web-") and chat and chat.venue_id and "🪑 TABLES" in reply["text"]:
        room = session.get(Venue, chat.venue_id)
        if room and room.name in reply["text"]:
            reply["seating"] = {
                "name": room.name, "category": room.category,
                "style": "library" if room.name == "The Hidden Archive" else "standard",
                "tables": [{"number": t.table_number, "seats": t.seats, "vip": bool(t.is_vip),
                            "status": t.status} for t in free_expired_tables(session, room)]
            }
    reply["kind"] = reply_kind(reply)          # what sort of answer this is (the website butler uses it)
    reply["language"] = language
    reply["choices"], reply["step"] = reply_choices(session, chat, reply)   # tap-able next steps (website)

    extra = getattr(chat, "_two_buttons", None) if chat else None
    if extra:
        reply["two_buttons"] = extra
    if chat is not None and getattr(chat, "_link", None):
        reply["link"] = chat._link
    if chat is not None and getattr(chat, "_rating", None):
        reply["rating"] = chat._rating

    # Answer in the chosen language (venue names and codes stay as they are)
    language = (chat.language if chat else None) or "en"
    if language != "en":
        reply["text"] = translator.from_english(reply["text"], language)
        for key in ["buttons", "two_buttons"]:
            if reply[key]:
                for k in list(reply[key]):
                    if k.endswith("_text"):
                        reply[key][k] = translator.from_english(reply[key][k], language)
        if reply["ad"]:
            reply["ad"]["caption"] = translator.from_english(reply["ad"]["caption"], language)
            reply["ad"]["button_text"] = translator.from_english(reply["ad"]["button_text"], language)

    session.commit()
    return reply


LANGUAGES = {"1": "en", "english": "en", "en": "en", "ingilis": "en", "английский": "en",
             "2": "az", "azerbaijani": "az", "az": "az", "azərbaycan": "az", "azerbaycan": "az", "азербайджанский": "az",
             "3": "ru", "russian": "ru", "ru": "ru", "русский": "ru", "rus": "ru"}

LANGUAGE_MENU = ("🌐 Choose your language / Dil seçin / Выберите язык:\n"
                 "1. English\n2. Azərbaycan dili\n3. Русский\n"
                 "Type 1, 2 or 3.")


APP_LINKS = {"ios_text": "🍏 App Store", "ios_url": "https://example.com/baku-social/app-store",
             "android_text": "▶️ Google Play", "android_url": "https://example.com/baku-social/google-play"}  # demo

PARTY_LINK = {"text": "🎉 Hosting a party of your own?",
              "url": "https://example.com/baku-social/host-a-party"}   # demo link


def add_party_link(chat):
    if chat is not None:
        chat._link = PARTY_LINK


def venues_overview(session):
    """Every venue we work with, grouped - shown on /start and when you type venues."""
    lines = ["🏙 OUR VENUES"]
    groups = [("Club", "🎧 Clubs"), ("Bar", "🍸 Bars"), ("Lounge", "🛋 Lounges"), ("Restaurant", "🍽 Restaurants")]
    for category, label in groups:
        names = [v.name for v in public_venues(session).filter(Venue.category == category).order_by(Venue.name).all()]
        if names:
            lines.append(label + ": " + ", ".join(names))
    return lines


def help_message(session):
    """The /start message: what the bot does + every venue we work with."""
    lines = [HELP_TEXT, ""] + venues_overview(session)
    lines.append("")
    lines.append("Tap a name below or type it to see how busy it is.")
    return "\n".join(lines)


def answer(session, chat, text, lowered, name, reply):

    # Choosing a language (/language)
    if chat and chat.step == "language":
        reset_booking(chat)
        choice = LANGUAGES.get(lowered) or LANGUAGES.get(text.strip().lower())
        if choice is None:
            return "Type 1, 2 or 3.\n\n" + LANGUAGE_MENU
        if choice != "en" and not translator.available():
            return ("🌐 Azerbaijani and Russian need a Groq key in the .env file (`GROQ_API_KEY`). "
                    "The bot stays in English for now.")
        chat.language = choice
        return {"en": "🌐 Language: English", "az": "🌐 Language set. I'll answer in Azerbaijani.",
                "ru": "🌐 Language set. I'll answer in Russian."}[choice]

    if lowered in ["language", "languages", "lang", "dil", "yazik"] or text.strip().lower() in ["/language", "язык", "dil"]:
        if chat:
            reset_booking(chat)
            chat.step = "language"
        return LANGUAGE_MENU

    # Venue owner mode: "owner PULSE-1259", then guests / women / tables / exit
    match = re.fullmatch(r"owner\s+([a-z]+-\d+)", lowered)
    if chat and match:
        venue = ft.owner_venue(session, match.group(1))
        if venue is None:
            return "That owner code doesn't match any venue."
        reset_booking(chat)
        chat.step = "owner"
        chat.venue_id = venue.id
        return ft.OWNER_HELP.format(name=venue.name)

    if chat and chat.step == "owner":
        venue = session.get(Venue, chat.venue_id)
        result = ft.owner_command(session, venue, lowered,
                                  lambda v: venue_message(session, v, venue_to_dict(session, v), False))
        if result is None:
            reset_booking(chat)
            chat.venue_id = None
            return "👋 Left owner mode."
        return result

    # Rating a visit (the bot asked "how was it?")
    if chat and chat.step == "rate":
        reservation = session.get(Reservation, chat.guests) if chat.guests else None
        stars = first_number(lowered)
        reset_booking(chat)
        if reservation and stars and 1 <= stars <= 5 and re.fullmatch(r"\d|one|two|three|four|five|\d stars?", lowered):
            venue = session.get(Venue, reservation.venue_id)
            return ft.save_rating(session, chat.telegram_id, venue, stars, reservation.id)
        # anything else: carry on as normal

    # Tapped a 1-5 rating button
    tap = re.fullmatch(r"(stars|feedback) (\d+) ([1-5])", lowered)
    if tap and chat:
        kind, res_id, score = tap.group(1), int(tap.group(2)), int(tap.group(3))
        reservation = session.get(Reservation, res_id)
        if reservation is None or reservation.telegram_id != str(chat.telegram_id):
            return "That rating button is not for one of your bookings."
        if chat.step == "rate":
            reset_booking(chat)
        if kind == "feedback":
            return ft.save_feedback(session, chat.telegram_id, res_id, score)
        venue = session.get(Venue, reservation.venue_id)
        return ft.save_rating(session, chat.telegram_id, venue, score, res_id)

    # Cancel works at any time
    if lowered in CANCEL_WORDS:
        if chat and chat.step:
            reset_booking(chat)
            return "😢 Booking cancelled - maybe next time! Type a venue name to look around."
        if chat:
            return start_cancel(session, chat)
        return "Nothing to cancel. Type help to see what I can do."

    # "cancel booking", "cancel my reservation" (no number) -> ask which one
    if chat and re.fullmatch(r"cancel\s+(my\s+)?(booking|reservation|table|it)s?", lowered):
        reset_booking(chat)
        return start_cancel(session, chat)

    if chat and re.fullmatch(r"cancel\s+(all|everything|all (my )?(bookings|reservations))", lowered):
        reset_booking(chat)
        return cancel_all(session, chat.telegram_id)

    # Greetings, help and the Home button (also forgets the last venue)
    if lowered in ["", "start", "help", "hi", "hello", "salam", "commands", "home", "menu home", "main menu",
                   "new", "restart", "start over", "back"]:
        if chat:
            reset_booking(chat)
            chat.venue_id = None
        add_party_link(chat)
        return help_message(session)

    # "change to table 4" / "move booking 5 to table 4" on a booking you already made
    move = re.search(r"\b(change|switch|move)\b.*\btable\s*#?(\d+)", lowered)
    if chat and move and chat.step not in BOOKING_STEPS:
        reset_booking(chat)
        named = re.search(r"(?:booking|#)\s*#?(\d+)", lowered[:move.start(2) - 6])
        return change_table(session, chat.telegram_id, int(move.group(2)),
                            int(named.group(1)) if named else None)

    # My history: places I've been and how I rated them
    if chat and re.fullmatch(r"(my )?(history|visits|past visits|places i('ve| have)? been|visited|my nights|past bookings)( all)?", lowered):
        reset_booking(chat)
        return history_message(session, chat, show_all=lowered.endswith("all"))

    # "change table" with no number, after booking
    if chat and chat.step not in BOOKING_STEPS and re.fullmatch(
            r"(change|switch|move)( my)?( booking)?( the| my)? table( please)?|another table|different table", lowered):
        return free_tables_for_booking(session, chat.telegram_id)

    # My bookings / cancel booking 3 / cancel 1, 3
    if chat and ("my booking" in lowered or "my reservation" in lowered
                 or lowered in ["bookings", "reservations", "my bookings list", "booked", "orders", "my orders"]):
        reset_booking(chat)
        return my_bookings_message(session, chat.telegram_id)

    if chat and lowered.startswith("cancel") and re.search(r"\d", lowered):
        reset_booking(chat)
        return cancel_several(session, chat.telegram_id, [int(n) for n in re.findall(r"\d+", lowered)])

    # Pay / lock in, split the bill
    if chat and (re.fullmatch(r"pay(\s+(now|for)?\s*#?\d+)?(\s+now)?", lowered)
                 or "lock in" in lowered or lowered in ["payment", "pay now", "how do i pay", "pay for it"]):
        if not (chat.step in BOOKING_STEPS):
            return pay_booking(session, chat, lowered)
        if re.search(r"\d", lowered):
            # "pay 3" in the middle of a new booking = pay booking #3, not "table 3"
            draft = session.get(Venue, chat.venue_id) if chat.venue_id else None
            return (pay_booking(session, chat, lowered) + "\n\n↩️ Back to your new booking"
                    + (" at " + draft.name if draft else "") + ": "
                    + (current_question(session, chat, draft) if draft else ""))

    if chat and re.fullmatch(r"(split|share)(\s+(the\s+)?(bill|cost|booking))?(\s+#?\d+)?", lowered):
        if not (chat.step in BOOKING_STEPS):
            return split_booking(session, chat, lowered)
        if re.search(r"\d", lowered):
            draft = session.get(Venue, chat.venue_id) if chat.venue_id else None
            return (split_booking(session, chat, lowered) + "\n\n↩️ Back to your new booking"
                    + (" at " + draft.name if draft else "") + ": "
                    + (current_question(session, chat, draft) if draft else ""))

    # "add sushi" / "remove vodka" at any step of a booking
    if chat and chat.step in BOOKING_STEPS and re.match(
            r"(add|remove|delete|take off|no more|without|drop)\b", lowered):
        venue = session.get(Venue, chat.venue_id) if chat.venue_id else None
        if venue is not None:
            return change_order(session, chat, venue, lowered) + "\n\n" + current_question(session, chat, venue)

    # "1 vodka, 1 sushi" while choosing guests or a table: add it to the order too
    if chat and chat.step in ["guests", "table", "waitlist"] and not re.fullmatch(r"[\d\s#]+", lowered):
        venue = session.get(Venue, chat.venue_id) if chat.venue_id else None
        if venue is not None and mentions_menu_item(session, venue, lowered) and not is_people_answer(lowered):
            return change_order(session, chat, venue, lowered) + "\n\n" + current_question(session, chat, venue)

    # In the middle of a booking? Then this message is the answer...
    if chat and chat.step:

        if is_booking_answer(session, chat, lowered):
            return continue_booking(session, chat, text, name)

        # ...unless it is clearly a different request, e.g. "busiest".
        saved = (chat.step, chat.guests, chat.table_number, chat.sponsor_id, chat.bottles)
        reset_booking(chat)
        result = normal_answer(session, chat, text, lowered, name, reply)

        if result == NOT_FOUND:
            # Not a request we know: stay in the booking and ask again
            chat.step, chat.guests, chat.table_number, chat.sponsor_id, chat.bottles = saved
            return continue_booking(session, chat, text, name)

        if saved[0] in BOOKING_STEPS:
            return "ℹ️ Booking stopped.\n\n" + result
        return result

    return normal_answer(session, chat, text, lowered, name, reply)


def venue_card(session, chat, venue, reply, sponsor=None, header=""):
    """The venue message + its 4 buttons + a picture ad."""

    if chat:
        reset_booking(chat)
        chat.venue_id = venue.id   # remember it for "book" / "4 people" / "menu"
        if sponsor is not None:
            chat.sponsor_id = sponsor.id   # remember the offer for the next booking

    info = venue_to_dict(session, venue)
    favourite = is_favourite(session, chat, venue)

    reply["found"] = True
    reply["venue"] = venue.name
    reply["venue_status"] = venue_stats(venue)["status"]   # Quiet / Moderate / Busy / Almost full
    reply["booking_url"] = info["booking_url"] or info["maps_url"]
    reply["maps_url"] = info["maps_url"]

    book_data = "book " + venue.name
    book_text = "📅 Book a table"
    if sponsor is not None:
        book_data += " offer " + str(sponsor.id)
        book_text = "📅 Book with offer"

    reply["buttons"] = {
        "b1_text": book_text, "b1_data": book_data,
        "url_text": "🗺 Directions", "url": info["maps_url"],
        "b3_text": "🍸 Menu", "b3_data": "menu " + venue.name,
        "b4_text": "💔 Unsave" if favourite else "❤️ Save", "b4_data": "fav " + venue.name
    }

    message = header + venue_message(session, venue, info, favourite)

    # Picture ad for another venue (offer pages don't get an extra ad)
    if sponsor is None and not venue.is_secret:
        ad = pick_sponsor(session, exclude_venue_id=venue.id)
        if ad and ad["has_picture"]:
            reply["ad"] = {
                "sponsor_id": ad["id"],
                "image_path": "/ads/" + str(ad["id"]) + ".png",
                "caption": "📢 " + ad["brand"] + " · Sponsored\n" + ad["message"],
                "button_text": "✨ See offer",
                "button_data": "offer " + str(ad["id"])
            }
        else:
            message += sponsor_block(ad)

        message += maybe_flash_teaser(session, chat, exclude_venue_id=venue.id)

    return message


def with_teaser(session, chat, message):
    return message + maybe_flash_teaser(session, chat)


def remember_options(chat, venues):
    """Remember the last suggestions, so 'poll' can send them to friends."""
    if chat is not None:
        chat.last_options = ",".join(str(v.id) for v in venues if v is not None)


def make_poll(session, chat, lowered):
    """Send a real Telegram poll the user can forward to friends."""

    if chat is None:
        return "Polls only work inside Telegram."

    # Venues named in the message, or the last suggestions
    venues = []
    names = re.sub(r"^(send\s+)?(a\s+)?(poll|vote)\s*(for|on|between|about)?", "", lowered)
    for part in re.split(r",|\band\b|\bor\b|\bvs\b", names):
        venue = find_venue(session, part.strip(), chat) if part.strip() else None
        if venue and venue not in venues:
            venues.append(venue)
    if len(venues) < 2 and chat.last_options:
        venues = [session.get(Venue, int(i)) for i in chat.last_options.split(",") if i]
        venues = [v for v in venues if v is not None]

    if len(venues) < 2:
        return ("Tell me what to vote on, e.g. poll pulse club, orbit club, velvet bar - "
                "or run a search first (busiest, compare, plan my night).")

    options = []
    for venue in venues[:10]:
        stats = venue_stats(venue)
        option = (venue.name + " · " + str(stats["occupancy"]) + "% full · "
                  + str(stats["female_ratio"]) + "% women")
        options.append(option[:100])

    sent = telegram_poll.send_poll(chat.telegram_id, "Where are we going tonight? 🍸", options)
    if sent:
        return ("📊 Poll sent above! Forward it to your friends' group chat - "
                "everyone votes, and you all see the results live.")

    lines = ["📊 Forward this to your friends and ask them to reply with a number:", "— — — — —",
             "Where are we going tonight? 🍸"]
    for number, option in enumerate(options, start=1):
        lines.append(str(number) + ". " + option)
    lines.append("— — — — —")
    lines.append("(For a real tap-to-vote poll, add `TELEGRAM_BOT_TOKEN` to the .env file.)")
    return "\n".join(lines)


def normal_answer(session, chat, text, lowered, name, reply):

    # Flash deal: "reveal"
    if has_word(lowered, REVEAL_WORDS) or lowered.strip() == "⚡":
        return reveal_flash(session, chat, reply)

    # Naming a secret bar unlocks it ("room 9", "book room 9", "menu the hidden archive")
    secret = guess_secret(session, lowered)
    if secret is not None:
        new = unlock_secret(session, chat, secret)
        if not has_word(lowered, BOOK_WORDS + MENU_WORDS):
            header = "🔓 You found a secret bar!\n\n" if new else ""
            return venue_card(session, chat, secret, reply, header=header)

    # Secret bars: list of clues
    if secret is None and has_word(lowered, SECRET_WORDS) and not has_word(lowered, BOOK_WORDS):
        return secrets_message(session, chat)

    # Favourites
    if chat and ("my favourite" in lowered or "my favorite" in lowered
                 or lowered in ["favourites", "favorites", "saved"]):
        return favourites_message(session, chat)

    if chat and (lowered.startswith("fav ") or lowered.startswith("save ")):
        venue = find_venue(session, lowered.split(" ", 1)[1], chat)
        if venue is None:
            return "Which venue? Type fav and the name, e.g. fav velvet bar"
        return toggle_favourite(session, chat, venue)

    # Offers: "offers" list, "offer 3" details
    sponsor = find_sponsor_in_text(session, lowered)
    if lowered.startswith("offer") and sponsor is not None:
        venue = session.get(Venue, sponsor.venue_id)
        details = offer_details_message(sponsor_to_dict(session, sponsor))
        if venue is None:
            return details
        venue_card(session, chat, venue, reply, sponsor=sponsor)
        return details

    if has_word(lowered, OFFER_WORDS) and not has_word(lowered, BOOK_WORDS):
        return offers_message(session)

    # --- Deciding where to go -------------------------------------------------

    # Poll for friends: "poll", "vote", "poll pulse club, orbit club"
    if re.match(r"(send\s+)?(a\s+)?(poll|vote)\b", lowered):
        return make_poll(session, chat, lowered)

    # Night plan: "plan my night", "plan tonight for 4", "night plan in old city"
    if re.search(r"\bplan\b", lowered) and not has_word(lowered, ["book"]):
        guests = first_number(lowered)
        area = find_area(session, lowered)
        stops = ft.plan_night(session, public_venues(session).all(), venue_stats, guests, area)
        remember_options(chat, [v for _, _, v in stops if v])
        return ft.plan_message(stops, venue_stats, guests) + "\n📊 Type poll to let your friends vote on it."

    # Compare: "compare pulse club and orbit club", "pulse club vs orbit club"
    if lowered.startswith("compare") or re.search(r"\b(vs|versus)\b", lowered):
        parts = re.split(r"\b(?:vs|versus|and|or|with)\b|,", re.sub(r"^compare\s+", "", lowered))
        found = []
        for part in parts:
            venue = find_venue(session, part.strip(), chat) if part.strip() else None
            if venue and venue not in found:
                found.append(venue)
        if len(found) < 2:
            return "Name two venues, e.g. compare pulse club and orbit club"
        a, b = found[0], found[1]
        remember_options(chat, [a, b])
        return (ft.compare_message(session, a, b, venue_stats(a), venue_stats(b), status_emoji, money)
                + "\n📊 Can't decide? Type poll to let your friends vote.")

    # Venue-specific questions: best time, ride, location (named, or the last venue viewed)
    def venue_from_text(words_to_drop):
        cleaned = re.sub(r"\b(" + words_to_drop + r")\b", " ", lowered).strip()
        venue = find_venue(session, cleaned, chat) if cleaned else None
        if venue is None and chat and chat.venue_id:
            venue = session.get(Venue, chat.venue_id)
        return venue

    if re.search(r"best time|when (to|should|is it|does it|do)|what time|peak|gets busy|busy at", lowered):
        venue = venue_from_text("best|time|when|to|go|should|we|i|is|it|does|get|gets|busy|what|peak|at|the|for")
        if venue is None:
            return "Which venue? e.g. best time pulse club"
        if chat:
            chat.venue_id = venue.id
        return ft.best_time_message(venue, venue_stats(venue))

    if has_word(lowered, ["ride", "taxi", "uber", "bolt", "cab", "lift"]) or "how much to get" in lowered or "how far" in lowered:
        venue = venue_from_text("ride|taxi|uber|bolt|cab|lift|to|how|much|far|is|get|a|the|price|cost|quote")
        if venue is None:
            return "Where to? e.g. ride to pulse club"
        if chat:
            chat.venue_id = venue.id
        return ft.ride_message(venue)

    if (has_word(lowered, ["location", "address", "directions"]) or re.search(r"\bwhere(\s+is|s|'s)\b", lowered)) \
            and not has_word(lowered, EVENT_WORDS):
        venue = venue_from_text("location|address|directions|where|is|it|the|of|what|s|how|to|get|there")
        if venue is None:
            return "Which venue? e.g. location pulse club"
        if chat:
            chat.venue_id = venue.id
        return "\n".join(["📍 " + venue.name, venue.location + ", Baku",
                          "🗺 " + maps_link(venue), ft.ride_line(venue)])

    # Ratings: "rate pulse club 5", "rate 4", "rate"
    if re.match(r"rate\b|rating\b", lowered) and chat:
        stars = re.search(r"\b([1-5])\b", lowered)
        venue = venue_from_text("rate|rating|stars|star|[1-5]|it|give|the")
        if venue is None:
            return "Which venue? e.g. rate pulse club 5"
        if not ft.has_booked(session, chat.telegram_id, venue):
            return "You can rate places you've booked through Baku Social - that keeps ratings honest."
        if not stars:
            return "How many stars for " + venue.name + "? e.g. rate " + venue.name.lower() + " 4"
        return ft.save_rating(session, chat.telegram_id, venue, int(stars.group(1)))

    # Vibe search: "lively club with more girls", "quiet bar with a free table", "cheap restaurant near"
    # Music taste: "what are you into?" / "into rap" / "techno" / "where for jazz"
    if re.fullmatch(r"(music|my music|taste|my taste|what (are you|am i) into|suggest|recommend( me)?( something)?|surprise me)", lowered):
        return ft.TASTE_QUESTION
    genre = ft.find_genre(lowered)
    if genre and (len(lowered.split()) <= 2 or re.search(r"\b(into|like|love|feel|mood|vibe|want|where|play|playing|music|night|tonight|for)\b", lowered)) \
            and find_venue(session, text, chat) is None:
        picks, message = ft.music_suggestion(session, genre, public_venues(session).all(), venue_stats, status_emoji,
                                             list_events(session))
        if picks:
            best = picks[0]
            if chat:
                chat.venue_id = best.id     # so "book" / "ratio" / "price" mean this place next
            set_extra_buttons(chat, "📅 Book " + best.name, "book " + best.name.lower(), "📍 " + best.name, best.name)
            remember_options(chat, picks)   # "poll" lets friends vote on these
        return message

    detail = venue_detail(session, chat, lowered)
    if detail is not None and find_venue(session, text, chat) is None:
        return detail

    if ft.is_vibe_search(lowered) and not lowered.startswith(("book", "reserve")) and find_venue(session, text, chat) is None:
        guests = first_number(lowered)
        results, wishes = ft.vibe_search(session, lowered, public_venues(session).all(), venue_stats,
                                         category_in_text(lowered), find_area(session, lowered), guests)
        remember_options(chat, [r[1] for r in results])
        return ft.vibe_message(results, wishes, status_emoji) + "\n📊 Type poll to let your friends vote."

    # Book a table: "book", "book velvet bar", "book pulse club offer 3", "...tbearly"
    if has_word(lowered, BOOK_WORDS):

        cleaned = re.sub(r"offer\s*#?\d+", " ", lowered)
        if sponsor is not None and sponsor.promo_code:
            cleaned = cleaned.replace(sponsor.promo_code.lower(), " ")
        cleaned = re.sub(
            r"\b(book|booking|reserve|reservation|table|tables|a|at|for|in|please|send|link|me|i|want|to|with|code|\d+|people|guests)\b",
            " ", cleaned).strip()
        venue = secret if secret is not None else None
        if venue is None:
            venue = find_venue(session, cleaned, chat) if cleaned else None

        if venue is None and sponsor is not None:
            venue = session.get(Venue, sponsor.venue_id)

        if venue is None and chat and chat.venue_id:
            venue = session.get(Venue, chat.venue_id)

        if venue is None:
            return "Which venue would you like to book? Type book and the name, e.g. book velvet bar"

        if venue.is_secret and venue.id not in unlocked_ids(session, chat):
            return "🤫 Find that place first - type secret bars for clues."

        if chat is None:
            return "Booking only works inside Telegram. 📞 Call " + venue.name + ": " + (venue.phone or "-")

        # "book room 9 for 4" -> 4 guests (the 9 is part of the name)
        without = re.sub(r"offer\s*#?\d+", " ", lowered).replace(venue.name.lower(), " ")
        if sponsor is not None and sponsor.promo_code:
            without = without.replace(sponsor.promo_code.lower(), " ")
        # "pulse table 6" -> table 6, not 6 guests
        wanted = re.search(r"table\s*(number\s*)?#?(\d+)", without)
        wanted_table = int(wanted.group(2)) if wanted else None
        if wanted:
            without = without.replace(wanted.group(0), " ")

        guests = first_number(without)
        return start_booking(session, chat, venue, guests, sponsor, wanted_table)

    # Menu / bottle list: "menu", "menu pulse club", "bottles at velvet bar"
    if has_word(lowered, MENU_WORDS):
        cleaned = re.sub(r"\b(menu|menus|bottle|bottles|drinks|food|prices|list|at|the|for|of|show|me)\b", " ", lowered).strip()
        venue = secret if secret is not None else (find_venue(session, cleaned, chat) if cleaned else None)
        if venue is None and chat and chat.venue_id:
            venue = session.get(Venue, chat.venue_id)
        if venue is None:
            return "Which venue's menu? e.g. menu velvet bar"
        if venue.is_secret and venue.id not in unlocked_ids(session, chat):
            return "🤫 Find that place first - type secret bars for clues."
        if chat:
            chat.venue_id = venue.id
        return menu_message(session, venue)

    # "4 people" right after looking at a venue -> start booking with 4 guests
    looks_like_people = is_people_answer(lowered) or has_word(lowered, ["people", "guests", "ppl", "pax", "persons"])
    number = first_number(lowered) if looks_like_people else None
    if (number is not None and chat and chat.venue_id and secret is None
            and find_venue(session, lowered, chat) is None
            and find_venue(session, re.sub(r"\d+", "", lowered), chat) is None):
        venue = session.get(Venue, chat.venue_id)
        if venue:
            return start_booking(session, chat, venue, number)

    # Tonight / tomorrow
    if has_word(lowered, TONIGHT_WORDS) and find_venue(session, lowered, chat) is None:
        return with_teaser(session, chat, tonight_message(session))

    # One event by name: "midnight house party"
    event = find_event(session, lowered)
    if event:
        info = event_to_dict(session, event)
        if not info["secret"] or event.venue_id in unlocked_ids(session, chat):
            return single_event_message(info)

    # All venues
    if lowered in ["venues", "all", "list", "all venues", "places", "our venues", "venue list"]:
        venues = public_venues(session).order_by(Venue.category, Venue.name).all()
        add_party_link(chat)
        return with_teaser(session, chat, venue_list_message(venues, "🏙 ALL VENUES (demo)"))

    # Category: clubs / bars / restaurants / lounges
    if lowered in CATEGORY_WORDS:
        category = CATEGORY_WORDS[lowered]
        venues = public_venues(session).filter(Venue.category == category).order_by(Venue.name).all()
        if len(venues) > 0:
            return with_teaser(session, chat, venue_list_message(
                venues, "🏙 " + category.upper() + "S IN BAKU (demo)"))

    # Venue search
    venue = find_venue(session, text, chat)
    if venue is not None:
        return venue_card(session, chat, venue, reply)

    # Area: "bars in old city", "nizami"
    area = find_area(session, lowered)
    if area:
        query = public_venues(session).filter(Venue.location == area)
        category = category_in_text(lowered)
        title = "📍 " + area.upper()
        if category:
            query = query.filter(Venue.category == category)
            title = "📍 " + category.upper() + "S IN " + area.upper()
        venues = query.order_by(Venue.name).all()
        if len(venues) > 0:
            return venue_list_message(venues, title + " (demo)")
        return "No " + (category.lower() + "s" if category else "venues") + " in " + area + " yet."

    # Busiest / quietest
    if has_word(lowered, BUSY_WORDS) or has_word(lowered, QUIET_WORDS):
        busiest = has_word(lowered, BUSY_WORDS)
        venues = public_venues(session).all()
        venues.sort(key=lambda v: venue_stats(v)["occupancy"], reverse=busiest)
        remember_options(chat, venues[:4])
        return with_teaser(session, chat, ranked_message(session, busiest=busiest))

    # Events / parties: "upcoming parties", "any parites tonight?"
    if has_word(lowered, EVENT_WORDS):
        all_events = list_events(session)
        today = datetime.now().strftime("%Y-%m-%d")
        upcoming = [e for e in all_events if str(e["date"]) >= today]   # past nights are hidden
        return events_message(upcoming or all_events, show_all=has_word(lowered, ["all"]))

    # A dish or bottle from the last venue's menu: "sushi platter"
    last = session.get(Venue, chat.venue_id) if chat and chat.venue_id else None
    if last is not None and mentions_menu_item(session, last, lowered):
        picked, unknown, error = parse_bottles(lowered, orderable_items(session, last))
        if picked:
            items = [session.get(MenuItem, i) for i in dict.fromkeys(picked)]
            return ("🍽 At " + last.name + ": " + ", ".join(i.name + " " + money(i.price) for i in items)
                    + "\n📅 Type book to reserve a table - you can pre-order it with your booking.")

    return NOT_FOUND


# Alerts (n8n calls this every 5 minutes): waitlist, hold reminders, "how was it?"

REMINDER_MINUTES = 30      # remind this long before a hold ends
RATING_AFTER_HOURS = 3     # ask for a rating this long after booking


def waitlist_due(session):
    """All messages the bot should send by itself right now."""

    messages = []
    now = datetime.now()
    cutoff = now - timedelta(hours=6)

    # 1. Waitlist: the table someone wanted is free
    for entry in session.query(Waitlist).filter(Waitlist.notified.isnot(True)).all():

        if entry.created_at and entry.created_at < cutoff:
            entry.notified = True   # too old, drop it
            continue

        table = session.get(Table, entry.table_id)
        venue = session.get(Venue, entry.venue_id)
        if table is None or venue is None:
            entry.notified = True
            continue

        free_expired_tables(session, venue)

        if table.status == "Available":
            entry.notified = True
            messages.append({
                "chat_id": entry.telegram_id,
                "text": "🔔 Good news! " + ("⭐ VIP table " if table.is_vip else "Table ")
                        + str(table.table_number) + " at " + venue.name + " is free now.\n"
                        "Type book " + venue.name.lower() + " table " + str(table.table_number)
                        + " to grab it before someone else does!"
            })

    # 2. Hold reminder: pending bookings that end within 30 minutes
    soon = now + timedelta(minutes=REMINDER_MINUTES)
    for r in session.query(Reservation).filter(Reservation.status == "Pending payment",
                                               Reservation.reminded.isnot(True)).all():
        if r.expires_at and now < r.expires_at <= soon:
            r.reminded = True
            venue = session.get(Venue, r.venue_id)
            minutes = int((r.expires_at - now).total_seconds() // 60) + 1
            messages.append({
                "chat_id": r.telegram_id,
                "text": "⏳ Your table at " + (venue.name if venue else "the venue") + " is held for "
                        + str(minutes) + " more minutes.\nType pay " + str(r.id)
                        + " to lock it in (demo), or cancel " + str(r.id) + " to free it."
            })

    # 3. Rating: a few hours after a booking, ask how it was
    asked_at = now - timedelta(hours=RATING_AFTER_HOURS)
    for r in session.query(Reservation).filter(Reservation.status.in_(["Pending payment", "Paid"]),
                                               Reservation.rating_asked.isnot(True)).all():
        if r.created_at and r.created_at <= asked_at:
            chat = get_chat(session, r.telegram_id)
            if chat.step:   # busy with something else - ask next time
                continue
            r.rating_asked = True
            chat.step = "rate"
            chat.guests = r.id   # which booking the rating is for
            venue = session.get(Venue, r.venue_id)
            messages.append({
                "chat_id": r.telegram_id,
                "text": "🌙 How was " + (venue.name if venue else "your night") + "?\n"
                        "Did it live up to the numbers? Tap 1-5 (or reply with a number) - "
                        "it helps everyone pick the right place.",
                "rating": ft.rating_buttons("", "stars " + str(r.id))
            })

    session.commit()
    return messages


# Simulated live updates

def simulate_occupancy(session):
    """
    Pretend time has passed: guests arrive or leave, and some walk-in tables
    get taken or freed. n8n calls this on a schedule.
    """

    results = []

    for venue in session.query(Venue).all():

        # Owners updated their own numbers in the last hour: keep the real numbers
        if venue.owner_updated_at and venue.owner_updated_at > datetime.now() - timedelta(hours=1):
            results.append({"venue": venue.name, "current_guests": venue.current_guests,
                            "status": venue_stats(venue)["status"], "owner_numbers": True})
            continue

        change = random.randint(-15, 15)
        guests = venue.current_guests + change

        # keep between 0 and capacity
        if guests < 0:
            guests = 0
        if guests > venue.capacity:
            guests = venue.capacity

        female = round(guests * random.uniform(0.35, 0.65))

        venue.current_guests = guests
        venue.female = female
        venue.male = guests - female

        # Some walk-in tables change (reserved tables are left alone)
        for table in session.query(Table).filter(Table.venue_id == venue.id).all():
            if table.status in ["Available", "Occupied"] and random.random() < 0.15:
                table.status = "Occupied" if table.status == "Available" else "Available"

        results.append({
            "venue": venue.name,
            "current_guests": guests,
            "status": venue_stats(venue)["status"]
        })

    session.commit()
    return results
