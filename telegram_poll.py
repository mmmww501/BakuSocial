# telegram_poll.py
# Sends a real Telegram poll ("Where are we going tonight?") straight from the API,
# so the user can forward it to their friends' group and everyone votes.
# Needs TELEGRAM_BOT_TOKEN in .env (the same token BotFather gave you).

import json
import os
import urllib.request
from dotenv import load_dotenv

load_dotenv()


def send_poll(chat_id, question, options):
    """True if Telegram accepted the poll, False otherwise (no token, no internet, ...)."""

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token or not chat_id or len(options) < 2:
        return False

    body = json.dumps({
        "chat_id": chat_id,
        "question": question,
        "options": [{"text": option} for option in options],
        "is_anonymous": False,
        "allows_multiple_answers": False
    }).encode("utf-8")

    request = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/sendPoll",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read()).get("ok", False)
    except Exception as error:
        print("Poll not sent:", error)
        return False
