# Baku Social — Telegram bot (class project)

Find out how busy Baku's restaurants, bars and clubs are, see the gender ratio,
upcoming parties and sponsored offers, and book or get directions — inside Telegram.
**All statistics, phone numbers, links and ads are demo data.**

## Local website

With the database set up, run `python run_api.py` in the project environment and open http://127.0.0.1:8001/site/. The website uses FastAPI directly by default. The optional website workflow can be tested with `?chat=n8n` after activating it locally. Telegram and schedules require n8n.

## How it fits together

```
Telegram user ──► n8n (Telegram Trigger)
                    │  POST /bot/reply  {"text": "velvet bar"}
                    ▼
                 FastAPI  (api.py)
                    │  venue_service.py  (search, stats, messages)
                    │  ai_promo.py       (Groq via LangChain, optional)
                    ▼
                 PostgreSQL  (models.py tables, view them in DataGrip)

n8n Schedule (every 10 min) ──► POST /simulate  (guests come and go)
```

## Files

| File | What it does |
|---|---|
| `main.py` | Original console version (unchanged) |
| `databasefile.py` | Connects to PostgreSQL using `.env` |
| `models.py` | Database tables (now with `phone` and `booking_url`) |
| `seed_data.py` | Puts the demo venues, tables, events and sponsors in the database |
| `add_contacts.py` | Adds the phone/booking columns to the existing table and fills them |
| `venue_service.py` | Search, occupancy, ratio, status and the bot's messages |
| `ai_promo.py` | Writes sponsored messages with Groq (falls back to plain text) |
| `api.py` | FastAPI endpoints |
| `n8n/telegram_bot_workflow.json` | The Telegram bot workflow |
| `n8n/occupancy_updates_workflow.json` | Updates the demo numbers every 10 minutes |

## Run it — in this order

1. **Install packages** (PyCharm terminal):
   `pip install -r requirements.txt`
2. **Update the database** — run this BEFORE the API, otherwise you get
   `column venues.phone does not exist`:
   `python add_contacts.py`
3. **Start the API**:
   `python run_api.py`
   Open http://127.0.0.1:8001/docs and try `/venues/search` with `velvet bar`.
4. **Telegram bot token**: in Telegram, BotFather → `/newbot` → copy the token.
   Put it in n8n (Credentials → Telegram API). Never put it in code or chat.
5. **Import the workflows** in n8n (Workflows → Import from File) and choose the
   Telegram credential on the 3 Telegram nodes.
6. **HTTPS for Telegram**: Telegram only talks to n8n through a public `https://`
   address. On a laptop use a tunnel (for example ngrok: `ngrok http 5678`, then set
   `WEBHOOK_URL` in n8n's docker-compose to that https address and restart), or run
   n8n on your DigitalOcean server.
7. **Activate** the three Telegram and schedule workflows and message your bot: `velvet bar`, `events`, `clubs`.

n8n runs in Docker, so it reaches the API at `http://host.docker.internal:8001`.
If your n8n is not in Docker, change it to `http://127.0.0.1:8001` in all
HTTP Request nodes.

## Optional: AI sponsored messages

Add to `.env`:
```
GROQ_API_KEY=your_key_here
```
(Optional `GROQ_MODEL=...` to pick another Groq model.) Restart the API.
Without a key the bot still works and shows the plain offer.

## Endpoints

| Method | Path | Use |
|---|---|---|
| GET | `/venues` | All venues (`?category=Club`) |
| GET | `/venues/search?name=VELVET` | One venue, capitals don't matter |
| GET | `/events` | Upcoming parties |
| GET | `/sponsors/random` | A random demo campaign |
| POST | `/bot/reply` | Used by n8n: `{"text": "..."}` → message + button links |
| POST | `/simulate` | Used by n8n: changes the demo occupancy |
