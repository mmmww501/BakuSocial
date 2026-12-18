# features.py
# The "help me decide where to go" tools of Baku Social:
#   ride quotes from Port Baku, best time to go, vibe search, compare,
#   night plan, ratings, owner commands and split-the-bill.
# venue_service.py calls these. All distances, prices and curves are demo data.

import math
import re
from datetime import datetime

from models import Venue, Table, Rating, Reservation, Event


# Ride quotes (demo) - everyone starts at Port Baku

START_AREA = "Port Baku"

# Rough position of each area on a map, in km from Port Baku (x = east, y = north)
AREA_POSITIONS = {
    "Port Baku": (0.0, 0.0),
    "Baku Boulevard": (-1.6, -0.9),
    "Sahil": (-2.3, -1.3),
    "Fountain Square": (-2.8, 0.6),
    "Nizami Street": (-3.1, 1.1),
    "Old City": (-3.4, -0.4),
    "Flame Towers": (-4.6, -0.6),
    "White City": (2.6, 1.4),
}

RIDE_BASE = 1.60        # AZN to start a ride
RIDE_PER_KM = 0.70      # AZN per km
RIDE_MINIMUM = 3.00     # AZN minimum fare
ROAD_FACTOR = 1.35      # roads are longer than a straight line


def venue_position(venue):
    """The area's position plus a small offset, so venues in one area differ a little."""
    x, y = AREA_POSITIONS.get(venue.location, (-2.0, 0.0))
    offset = (venue.id % 5) * 0.15
    return x + offset, y - offset / 2


def distance_km(a, b):
    """Road distance between two (x, y) points."""
    straight = math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)
    return max(0.6, straight * ROAD_FACTOR)


def ride_quote(start, end):
    """Distance, price and time for a ride (demo numbers, not real taxi prices)."""
    km = distance_km(start, end)
    price = max(RIDE_MINIMUM, RIDE_BASE + RIDE_PER_KM * km)
    minutes = round(4 + km * 2.6)
    return {"km": round(km, 1), "price": round(price, 2), "minutes": minutes}


def ride_from_start(venue):
    return ride_quote(AREA_POSITIONS[START_AREA], venue_position(venue))


def ride_line(venue):
    q = ride_from_start(venue)
    return ("🚕 From " + START_AREA + ": " + str(q["km"]) + " km · ~" + f"{q['price']:.2f}"
            + " AZN · " + str(q["minutes"]) + " min (demo)")


def ride_message(venue):
    q = ride_from_start(venue)
    return "\n".join([
        "🚕 RIDE TO " + venue.name.upper() + " (demo quote)",
        "From: " + START_AREA,
        "To: " + venue.name + ", " + venue.location,
        "Distance: " + str(q["km"]) + " km",
        "Time: about " + str(q["minutes"]) + " min",
        "Price: about " + f"{q['price']:.2f}" + " AZN",
        "",
        "Demo prices, not real taxi fares."
    ])


# Best time to go - how busy a venue usually gets through the night (0-100)

NIGHT_CURVES = {
    "Club":       {"21:00": 20, "22:00": 40, "23:00": 65, "00:00": 90, "01:00": 100, "02:00": 85, "03:00": 50},
    "Lounge":     {"19:00": 35, "20:00": 55, "21:00": 75, "22:00": 90, "23:00": 100, "00:00": 85, "01:00": 55},
    "Bar":        {"18:00": 30, "19:00": 50, "20:00": 70, "21:00": 85, "22:00": 100, "23:00": 90, "00:00": 60},
    "Restaurant": {"17:00": 25, "18:00": 45, "19:00": 80, "20:00": 100, "21:00": 85, "22:00": 55, "23:00": 25},
    "Speakeasy":  {"20:00": 30, "21:00": 55, "22:00": 80, "23:00": 100, "00:00": 90, "01:00": 60, "02:00": 30},
}


def night_curve(venue, stats):
    """The usual night for this type of venue, scaled to how popular it is right now."""
    curve = NIGHT_CURVES.get(venue.category, NIGHT_CURVES["Bar"])
    peak = min(100, 60 + stats["occupancy"] * 0.4)   # a busy venue peaks higher
    return [(hour, round(value * peak / 100)) for hour, value in curve.items()]


def bar(percent):
    filled = round(percent / 10)
    return "▓" * filled + "░" * (10 - filled)


def best_time_message(venue, stats):

    curve = night_curve(venue, stats)
    peak_hour, peak_value = max(curve, key=lambda p: p[1])

    # A good time to arrive: the last hour before it gets 75%+ full
    arrive = curve[0][0]
    for hour, value in curve:
        if value >= 75:
            break
        arrive = hour

    lines = ["⏰ " + venue.name.upper() + " — A TYPICAL NIGHT (demo)", ""]
    for hour, value in curve:
        lines.append(hour + "  " + bar(value) + "  " + str(value) + "%")

    lines.append("")
    lines.append("🔥 Busiest around " + peak_hour + " (~" + str(peak_value) + "%)")
    lines.append("💡 Arrive by " + arrive + " to get a table without a wait")
    lines.append("Right now: " + str(stats["occupancy"]) + "% full")
    return "\n".join(lines)


def peak_line(venue, stats):
    curve = night_curve(venue, stats)
    peak_hour, _ = max(curve, key=lambda p: p[1])
    return "⏰ Busiest around " + peak_hour + " · type best time"


# Ratings

def rating_summary(session, venue):
    rows = session.query(Rating).filter(Rating.venue_id == venue.id).all()
    if len(rows) == 0:
        return None, 0
    average = sum(r.stars for r in rows) / len(rows)
    return round(average, 1), len(rows)


def rating_line(session, venue):
    average, count = rating_summary(session, venue)
    if count == 0:
        return None
    return "⭐ " + str(average) + " from " + str(count) + " rating" + ("s" if count != 1 else "")


def save_rating(session, telegram_id, venue, stars, reservation_id=None):
    """One rating per person per venue - a new one replaces the old one."""

    old = (
        session.query(Rating)
        .filter(Rating.telegram_id == str(telegram_id), Rating.venue_id == venue.id)
        .first()
    )
    if old:
        session.delete(old)

    session.add(Rating(telegram_id=str(telegram_id), venue_id=venue.id,
                       reservation_id=reservation_id, stars=stars, created_at=datetime.now()))
    session.flush()

    average, count = rating_summary(session, venue)
    return ("Thanks! You gave " + venue.name + " " + "⭐" * stars + "\n"
            "It now has ⭐ " + str(average) + " from " + str(count) + " rating" + ("s" if count != 1 else "") + ".")


def has_booked(session, telegram_id, venue):
    """Only people who booked a venue through the bot can rate it."""
    return (
        session.query(Reservation.id)
        .filter(Reservation.telegram_id == str(telegram_id),
                Reservation.venue_id == venue.id,
                Reservation.status != "Cancelled")
        .first()
        is not None
    )


# Vibe search: "lively club with more girls", "quiet bar with a free table", "cheap restaurant"

VIBE_WORDS = {
    "lively": ["lively", "busy", "packed", "party", "hype", "fun", "crowded", "popular", "buzzing"],
    "quiet": ["quiet", "chill", "calm", "relaxed", "date", "romantic", "cozy", "cosy", "empty"],
    "girls": ["girls", "ladies", "women", "female", "females"],
    "guys": ["guys", "men", "boys", "male", "males"],
    "table": ["table", "seat", "seats", "sit"],
    "cheap": ["cheap", "budget", "affordable", "cheaper", "inexpensive"],
    "close": ["close", "near", "nearby", "closest"],
}


def vibe_wishes(text):
    words = re.findall(r"[a-z]+", text.lower())
    wishes = []
    for wish, keys in VIBE_WORDS.items():
        if any(k in words for k in keys):
            wishes.append(wish)
    return wishes


def is_vibe_search(text):
    """A search for a kind of night, not a single venue."""
    wishes = vibe_wishes(text)
    strong = [w for w in wishes if w in ["girls", "guys", "cheap", "close", "table"]]
    return len(strong) >= 1 or len(wishes) >= 2 or (
        len(wishes) == 1 and re.search(r"\b(with|for|somewhere|place|where|looking|want)\b", text.lower()) is not None
    )


def vibe_search(session, text, venues, stats_of, category=None, area=None, guests=None):
    """Score every venue against what the person asked for; return the best 3 with reasons."""

    wishes = vibe_wishes(text)
    results = []

    for venue in venues:
        if category and venue.category != category:
            continue
        if area and venue.location != area:
            continue

        stats = stats_of(venue)
        free_tables = [t for t in session.query(Table).filter(Table.venue_id == venue.id).all()
                       if t.status == "Available" and (guests is None or (t.seats or 0) >= guests)]
        ride = ride_from_start(venue)

        score = 0
        reasons = []

        if "lively" in wishes:
            score += stats["occupancy"]
            reasons.append(str(stats["occupancy"]) + "% full")
        if "quiet" in wishes:
            score += 100 - stats["occupancy"]
            reasons.append(("only " if stats["occupancy"] < 50 else "") + str(stats["occupancy"]) + "% full")
        if "girls" in wishes:
            score += (stats["female_ratio"] - 50) * 3
            reasons.append(str(stats["female_ratio"]) + "% women")
        if "guys" in wishes:
            score += (stats["male_ratio"] - 50) * 3
            reasons.append(str(stats["male_ratio"]) + "% men")
        if "table" in wishes or guests:
            if free_tables:
                score += 40
                reasons.append(str(len(free_tables)) + " free table" + ("s" if len(free_tables) != 1 else ""))
            else:
                score -= 100
        if "cheap" in wishes:
            score += (400 - venue.table_price) / 4
            reasons.append("tables from " + f"{venue.table_price:.0f}" + " AZN")
        if "close" in wishes:
            score += 60 - ride["km"] * 10
            reasons.append(str(ride["km"]) + " km away")

        if not wishes:
            score += stats["occupancy"]

        # never send people to a full place
        if stats["status"] == "Almost full" and "lively" not in wishes:
            score -= 30

        results.append((score, venue, stats, reasons, ride))

    results.sort(key=lambda r: r[0], reverse=True)
    return results[:3], wishes


def vibe_message(results, wishes, status_emoji):

    if len(results) == 0:
        return "😕 Nothing matches that right now. Try fewer wishes, e.g. lively club."

    names = {"lively": "lively", "quiet": "quiet", "girls": "more women", "guys": "more men",
             "table": "a free table", "cheap": "cheaper", "close": "close by"}
    wanted = ", ".join(names[w] for w in wishes) or "best right now"

    lines = ["🔎 BEST MATCHES — " + wanted + " (demo)", ""]
    for number, (score, venue, stats, reasons, ride) in enumerate(results, start=1):
        lines.append(str(number) + ". " + status_emoji(stats["status"]) + " " + venue.name
                     + " (" + venue.category + ", " + venue.location + ")")
        lines.append("   " + " · ".join(reasons + ["🚕 ~" + f"{ride['price']:.0f}" + " AZN"]))
    lines.append("")
    lines.append("Type a name for details, or book + name.")
    return "\n".join(lines)


# Compare two venues

def compare_message(session, a, b, stats_a, stats_b, status_emoji, money):

    def free_tables(venue):
        return len([t for t in session.query(Table).filter(Table.venue_id == venue.id).all()
                    if t.status == "Available"])

    ride_a, ride_b = ride_from_start(a), ride_from_start(b)
    rate_a, count_a = rating_summary(session, a)
    rate_b, count_b = rating_summary(session, b)

    def row(label, left, right):
        return label + ": " + str(left) + "  |  " + str(right)

    lines = [
        "⚖️ " + a.name.upper() + "  vs  " + b.name.upper() + " (demo)",
        "",
        row("Crowd", status_emoji(stats_a["status"]) + " " + str(stats_a["occupancy"]) + "%",
            status_emoji(stats_b["status"]) + " " + str(stats_b["occupancy"]) + "%"),
        row("Free places", stats_a["available"], stats_b["available"]),
        row("Women / men", str(stats_a["female_ratio"]) + " / " + str(stats_a["male_ratio"]),
            str(stats_b["female_ratio"]) + " / " + str(stats_b["male_ratio"])),
        row("Free tables", free_tables(a), free_tables(b)),
        row("Table from", money(a.table_price), money(b.table_price)),
        row("Ride from " + START_AREA, f"{ride_a['price']:.2f}" + " AZN", f"{ride_b['price']:.2f}" + " AZN"),
        row("Rating", ("⭐ " + str(rate_a)) if count_a else "-", ("⭐ " + str(rate_b)) if count_b else "-"),
    ]

    # Simple verdict: a lively place with a table you can actually get, without a long ride
    def points(venue, stats, ride):
        p = stats["occupancy"] if stats["status"] != "Almost full" else 40
        p += 15 if free_tables(venue) > 0 else -40
        p -= ride["price"]
        return p

    best = a if points(a, stats_a, ride_a) >= points(b, stats_b, ride_b) else b
    lines.append("")
    lines.append("👉 " + best.name + " looks like the better night right now: busy enough, a free table, a fair ride.")
    lines.append("Type book " + best.name.lower() + " to reserve.")
    return "\n".join(lines)


# Night plan: dinner -> drinks -> club

def plan_night(session, venues, stats_of, guests=None, area=None):

    def has_table(venue):
        return any(t.status == "Available" and (guests is None or (t.seats or 0) >= guests)
                   for t in session.query(Table).filter(Table.venue_id == venue.id).all())

    def pick(category, position, prefer_busy):
        best, best_score = None, None
        for venue in venues:
            if venue.category not in category or not has_table(venue):
                continue
            if area and venue.location != area and category == ["Restaurant"]:
                continue
            stats = stats_of(venue)
            if stats["status"] == "Almost full":
                continue
            km = distance_km(position, venue_position(venue))
            vibe = stats["occupancy"] if prefer_busy else 100 - abs(stats["occupancy"] - 55)
            score = vibe - km * 8
            if best_score is None or score > best_score:
                best, best_score = venue, score
        return best

    start = AREA_POSITIONS[START_AREA]
    if area in AREA_POSITIONS:
        start = AREA_POSITIONS[area]

    dinner = pick(["Restaurant"], start, prefer_busy=False)
    drinks = pick(["Bar", "Lounge"], venue_position(dinner) if dinner else start, prefer_busy=True)
    club = pick(["Club"], venue_position(drinks) if drinks else start, prefer_busy=True)

    return [("20:00", "🍽 Dinner", dinner), ("22:00", "🍸 Drinks", drinks), ("00:00", "🎧 Club", club)]


def plan_message(stops, stats_of, guests=None):

    lines = ["🌙 YOUR NIGHT PLAN" + (" FOR " + str(guests) if guests else "") + " (demo)", ""]
    previous = AREA_POSITIONS[START_AREA]
    previous_name = START_AREA
    total_rides = 0

    for time, label, venue in stops:
        if venue is None:
            lines.append(time + "  " + label + ": nothing with a free table right now")
            continue
        stats = stats_of(venue)
        ride = ride_quote(previous, venue_position(venue))
        total_rides += ride["price"]
        lines.append(time + "  " + label + ": " + venue.name + " (" + venue.location + ")")
        lines.append("        " + str(stats["occupancy"]) + "% full · " + str(stats["female_ratio"])
                     + "% women · 🚕 " + str(ride["km"]) + " km from " + previous_name
                     + ", ~" + f"{ride['price']:.2f}" + " AZN")
        previous = venue_position(venue)
        previous_name = venue.name

    lines.append("")
    lines.append("🚕 Rides in total: about " + f"{total_rides:.2f}" + " AZN")
    lines.append("📅 Type book + a name to reserve any stop.")
    return "\n".join(lines)


# Venue owner commands: "owner PULSE-1259", then "guests 180", "women 90 men 70", "table 3 free"

OWNER_HELP = (
    "🔑 OWNER MODE — {name}\n"
    "Update your live numbers (they show to guests right away):\n"
    "• guests 180 - people inside now\n"
    "• women 90 men 70 - the crowd mix\n"
    "• table 3 free / table 3 taken\n"
    "• status - see what guests see\n"
    "• exit - leave owner mode"
)


def owner_venue(session, code):
    return session.query(Venue).filter(Venue.owner_code == code.upper()).first()


def crowd_number(lowered, words):
    """'women 90 men 70' or '90 women 70 men' -> the number next to the word."""
    after = re.search(r"\b(?:" + words + r")\s+(\d+)", lowered)
    before = re.search(r"(\d+)\s+(?:" + words + r")\b", lowered)
    # "100 women 80 men" starts with a number -> numbers come BEFORE the words
    if re.match(r"\s*\d", lowered) and before:
        return int(before.group(1))
    if after:
        return int(after.group(1))
    return int(before.group(1)) if before else None


# Clickable 1-5 ratings: 😡 😕 😐 🙂 🤩
RATING_FACES = ["😡", "😕", "😐", "🙂", "🤩"]


def rating_buttons(question, prefix):
    """A follow-up message with 5 tap buttons, e.g. prefix 'stars 12' -> data 'stars 12 1'..'stars 12 5'."""
    return {"question": question,
            "labels": [face + " " + str(n) for n, face in enumerate(RATING_FACES, start=1)],
            "data": [prefix + " " + str(n) for n in range(1, 6)]}


def save_feedback(session, telegram_id, reservation_id, score):
    from models import BookingFeedback
    old = (session.query(BookingFeedback)
           .filter(BookingFeedback.telegram_id == str(telegram_id),
                   BookingFeedback.reservation_id == reservation_id).first())
    changed = old is not None
    if old:
        old.score = score
    else:
        session.add(BookingFeedback(telegram_id=str(telegram_id), reservation_id=reservation_id,
                                    score=score, created_at=datetime.now()))
    session.flush()
    replies = {
        1: "🙏 Sorry booking was a hassle! Thanks for telling us - we'll make it smoother.",
        2: "🙏 Sorry it wasn't smoother. Thanks for the honest feedback - we're on it.",
        3: "👍 Thanks! We'll keep making booking quicker.",
        4: "😊 Thanks! Glad booking went well. Enjoy your night!",
        5: "🎉 Thank you! So glad it was smooth. Have an amazing night!",
    }
    if changed:
        return "✏️ Changed your rating to " + str(score) + "/5. " + replies[score]
    return replies[score]


def owner_command(session, venue, lowered, venue_message_for):
    """Handle one owner message. Returns the reply text, or None to leave owner mode."""

    if lowered in ["exit", "done", "logout", "quit", "leave"]:
        return None

    if lowered in ["status", "help", "owner"]:
        return OWNER_HELP.format(name=venue.name) + "\n\n" + venue_message_for(venue)

    changed = []

    match = re.search(r"guests?\s+(\d+)|(\d+)\s+guests?|inside\s+(\d+)", lowered)
    if match:
        guests = int(next(g for g in match.groups() if g))
        guests = max(0, min(guests, venue.capacity))
        old_total = venue.current_guests or 1
        women_share = (venue.female or 0) / old_total if old_total else 0.5
        venue.current_guests = guests
        venue.female = round(guests * women_share)
        venue.male = guests - venue.female
        changed.append(str(guests) + " guests inside")

    w = crowd_number(lowered, "women|girls|ladies|female")
    m = crowd_number(lowered, "men|guys|boys|male")
    if w is not None and m is not None:
        if w + m > venue.capacity:
            return "That's more than your capacity of " + str(venue.capacity) + "."
        venue.female, venue.male, venue.current_guests = w, m, w + m
        changed.append(str(w) + " women, " + str(m) + " men")

    for number, state in re.findall(r"table\s*(\d+)\s*(free|available|open|taken|occupied|full)", lowered):
        table = (
            session.query(Table)
            .filter(Table.venue_id == venue.id, Table.table_number == int(number))
            .first()
        )
        if table is None:
            return "You don't have a table " + number + "."
        if table.status == "Reserved":
            return "Table " + number + " is reserved by a Baku Social guest - it frees up when their hold ends."
        table.status = "Available" if state in ["free", "available", "open"] else "Occupied"
        changed.append("table " + number + " " + ("free" if table.status == "Available" else "taken"))

    if not changed:
        return "I didn't get that. " + OWNER_HELP.format(name=venue.name)

    venue.owner_updated_at = datetime.now()
    session.flush()
    return "✅ Updated: " + ", ".join(changed) + ".\nGuests see it right away. Type status to check, or exit."


# Split the bill

def split_message(venue, table, reservation, dress):
    per_person = reservation.total_price / (reservation.guests or 1)
    lines = [
        "📤 Forward this to your friends:",
        "— — — — —",
        "🎉 Tonight: " + venue.name + " (" + venue.location + ")",
        "🪑 " + ("VIP table " if table and table.is_vip else "Table ") + str(table.table_number if table else "?")
        + " · " + str(reservation.guests) + " people",
        "💸 Your share: " + f"{per_person:.2f}" + " AZN each",
    ]
    if dress:
        lines.append(dress)
    lines.append("🍸 Booked with Baku Social")
    return "\n".join(lines)


def dress_line(session, venue):
    """Dress code and age rule, taken from the venue's event."""
    event = session.query(Event).filter(Event.venue_id == venue.id).first()
    if event is None:
        return None
    return "👔 Dress code: " + event.dress_code + " · ✅ " + event.entry_requirement



# ---------- Music taste: "what are you into?" -> where to go ----------

# The music each venue is known for (demo data)
VENUE_MUSIC = {
    "Pulse Club": ["techno", "house"],
    "Midnight Lounge": ["deep house", "house", "rap"],
    "Neon Garage": ["rap", "hip hop", "trap"],
    "Orbit Club": ["house", "edm", "pop"],
    "Velvet Bar": ["r&b", "rap", "pop"],
    "Amber Rooftop": ["chill", "deep house"],
    "Nizami Jazz Room": ["jazz", "soul"],
    "Icheri Wine Bar": ["acoustic", "chill", "jazz"],
    "Boulevard Social": ["disco", "funk", "r&b"],
    "Velour Lounge": ["r&b", "afro", "rap"],
}

# What people type -> one genre
GENRE_WORDS = {
    "rap": "rap", "hip hop": "rap", "hiphop": "rap", "hip-hop": "rap", "trap": "rap", "drill": "rap",
    "techno": "techno", "tekno": "techno",
    "house": "house", "deep house": "deep house", "deephouse": "deep house", "edm": "house", "electronic": "techno",
    "jazz": "jazz", "soul": "jazz", "blues": "jazz",
    "r&b": "r&b", "rnb": "r&b", "r and b": "r&b",
    "afro": "afro", "afrobeats": "afro", "amapiano": "afro",
    "disco": "disco", "funk": "disco", "retro": "disco",
    "chill": "chill", "lounge": "chill", "acoustic": "chill", "relax": "chill",
    "pop": "pop",
}
GENRE_EMOJI = {"rap": "🎤", "techno": "🎧", "house": "🏠", "deep house": "🌊", "jazz": "🎷",
               "r&b": "💃", "afro": "🥁", "disco": "🪩", "chill": "🌅", "pop": "✨"}

TASTE_QUESTION = ("🎵 What are you into tonight, sir?\n"
                  "🎤 Rap · 🎧 Techno · 🏠 House · 🎷 Jazz · 💃 R&B · 🥁 Afro · 🪩 Disco · 🌅 Chill\n"
                  "Type one, e.g. into rap - and I'll tell you where to go.")


def find_genre(lowered):
    for words in sorted(GENRE_WORDS, key=len, reverse=True):   # "deep house" before "house"
        if re.search(r"(?<![a-z])" + re.escape(words) + r"(?![a-z])", lowered):
            return GENRE_WORDS[words]
    return None


def music_suggestion(session, genre, venues, venue_stats, status_emoji, events):
    """Best places for a music taste right now: matching venues, liveliest first (but not packed)."""
    matches = []
    for venue in venues:
        styles = VENUE_MUSIC.get(venue.name, [])
        if genre in styles or (genre == "house" and "deep house" in styles):
            stats = venue_stats(venue)
            score = stats["occupancy"] if stats["status"] != "Almost full" else 35
            score += 10 if styles and styles[0] == genre else 0       # it's their main sound
            matches.append((score, venue, stats))
    matches.sort(key=lambda m: m[0], reverse=True)

    emoji = GENRE_EMOJI.get(genre, "🎵")
    if not matches:
        return [], emoji + " Nobody's really playing " + genre + " tonight, sir. Try busiest to see where it's lively."

    lines = [emoji + " " + genre.upper() + " TONIGHT - your butler's picks (demo)", ""]
    for number, (score, venue, stats) in enumerate(matches[:3], start=1):
        ride = ride_from_start(venue)
        lines.append(str(number) + ". " + status_emoji(stats["status"]) + " " + venue.name + " (" + venue.category + ", " + venue.location + ")")
        lines.append("   " + str(stats["occupancy"]) + "% full · 👩 " + str(stats["female_ratio"]) + "% · 🚕 ~"
                     + f"{ride['price']:.0f}" + " AZN · plays " + ", ".join(VENUE_MUSIC[venue.name]))

    today = datetime.now().strftime("%Y-%m-%d")
    on = [e for e in events if genre.split()[-1] in (e.get("music") or "").lower() and (e.get("date") or "") >= today]
    if on:
        lines.append("")
        lines.append("🎉 Coming up: " + "; ".join(e["name"] + " @ " + e["venue"] + " (" + e["date"] + ")" for e in on[:2]))

    best = matches[0][1]
    lines.append("")
    lines.append("👉 My pick: " + best.name + ". Type book " + best.name.lower() + " to get a table.")
    return [m[1] for m in matches[:3]], "\n".join(lines)
