# api.py
# FastAPI server - connects the database to n8n / Telegram.
# Run with:   python run_api.py
# Then open:  http://127.0.0.1:8001/docs   to try every endpoint.

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from databasefile import engine
from models import Venue, Sponsor
import venue_service


app = FastAPI(
    title="Baku Social API",
    description="Restaurants, bars, clubs and parties in Baku. All statistics are demo data."
)


class BotMessage(BaseModel):
    text: str = ""
    telegram_id: str | None = None   # who is chatting (remembers their booking)
    name: str | None = None          # their first name, saved on reservations
    button: bool = False             # True when it came from tapping a button


@app.get("/")
def home():
    return {"message": "Baku Social API is running", "docs": "/docs"}


@app.get("/venues")
def all_venues(category: str | None = None):
    """All venues. Optional: ?category=Club / Bar / Restaurant"""

    with Session(engine) as session:

        query = venue_service.public_venues(session)   # secret bars stay hidden

        if category:
            query = query.filter(Venue.category.ilike(category))

        results = []
        for venue in query.order_by(Venue.name).all():
            results.append(venue_service.venue_to_dict(session, venue))

        return results


@app.get("/venues/search")
def search_venue(name: str):
    """Find one venue, capital letters don't matter: ?name=velvet bar"""

    with Session(engine) as session:

        venue = venue_service.find_venue(session, name)

        if venue is None:
            raise HTTPException(status_code=404, detail="Venue not found")

        return venue_service.venue_to_dict(session, venue)


@app.get("/events")
def events():
    with Session(engine) as session:
        return venue_service.list_events(session)


@app.get("/sponsors/random")
def random_sponsor(exclude_venue_id: int | None = None):
    with Session(engine) as session:

        sponsor = venue_service.pick_sponsor(session, exclude_venue_id)

        if sponsor is None:
            raise HTTPException(status_code=404, detail="No campaigns")

        return sponsor


@app.post("/bot/reply")
def bot_reply(message: BotMessage):
    """n8n sends the user's Telegram text here and gets the reply back."""

    with Session(engine) as session:
        return venue_service.bot_reply(
            session, message.text, message.telegram_id, message.name, message.button
        )


@app.post("/simulate")
def simulate():
    """n8n calls this on a schedule to change the demo occupancy numbers."""

    with Session(engine) as session:
        return {
            "updated": venue_service.simulate_occupancy(session),
            "demo_data": True
        }


@app.get("/venues/{venue_id}/menu")
def venue_menu(venue_id: int):
    """Food, drinks and bottle list with prices."""

    with Session(engine) as session:

        venue = session.get(Venue, venue_id)
        if venue is None or venue.is_secret:
            raise HTTPException(status_code=404, detail="Venue not found")

        items = []
        for item in venue_service.menu_items(session, venue):
            items.append({"section": item.section, "name": item.name, "price": item.price})
        return items


@app.get("/offers")
def offers():
    """All Tonight Baku offers with their promo codes."""

    with Session(engine) as session:
        results = []
        for sponsor in venue_service.regular_sponsors(session).order_by(Sponsor.id).all():
            results.append(venue_service.sponsor_to_dict(session, sponsor))
        return results


@app.get("/ads/{sponsor_id}.png")
def ad_picture(sponsor_id: int):
    """The picture ad n8n sends to Telegram."""

    with Session(engine) as session:
        sponsor = session.get(Sponsor, sponsor_id)
        path = venue_service.ad_file(session, sponsor) if sponsor else None

    if path is None:
        raise HTTPException(status_code=404, detail="No picture for this offer")

    return FileResponse(path, media_type="image/png")


@app.post("/waitlist/due")
def waitlist_due():
    """n8n calls this every 5 minutes: waitlist alerts, hold reminders and rating questions."""

    with Session(engine) as session:
        return {"messages": venue_service.waitlist_due(session)}


# The website (HTML + JavaScript in the "site" folder): http://localhost:8001/site/
# Added last, so it never hides an API route above.
import os
from fastapi.staticfiles import StaticFiles

SITE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
if os.path.isdir(SITE_DIR):
    app.mount("/site", StaticFiles(directory=SITE_DIR, html=True), name="site")
