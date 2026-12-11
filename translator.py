# translator.py
# Azerbaijani and Russian for the bot, using Groq through LangChain (LCEL).
# Messages are written in English; this translates them on the way out,
# and translates what the user types into English on the way in.
# Needs GROQ_API_KEY in .env. Without it, everything stays in English.

import os
from dotenv import load_dotenv

load_dotenv()

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
NAMES = {"az": "Azerbaijani", "ru": "Russian", "en": "English"}

# Remember translations, so the same message isn't translated twice
cache = {}
chain = None


def available():
    return bool(os.getenv("GROQ_API_KEY"))


def get_chain():
    """prompt -> Groq model -> plain text (built once)."""
    global chain
    if chain is None:
        from langchain_groq import ChatGroq
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import StrOutputParser

        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You translate messages for a Telegram nightlife bot in Baku. "
             "Translate the user's text into {language}. Keep every emoji, number, price, time, "
             "line break and bullet exactly where it is. Do NOT translate venue names "
             "(e.g. Pulse Club, Velvet Bar, Room 9), promo codes (e.g. TBVIP15, FLASH15NEON), "
             "passwords in quotes, or links. Reply with the translation only."),
            ("human", "{text}")
        ])
        llm = ChatGroq(model=GROQ_MODEL, temperature=0)
        chain = prompt | llm | StrOutputParser()
    return chain


def translate(text, language):
    if not text or language == "en" and text.isascii():
        return text
    if not available():
        return text

    key = language + "|" + text
    if key in cache:
        return cache[key]

    try:
        result = get_chain().invoke({"language": NAMES.get(language, "English"), "text": text}).strip()
        cache[key] = result
        return result
    except Exception as error:
        print("Translation failed, sending English:", error)
        return text


def from_english(text, language):
    """English message -> Azerbaijani / Russian."""
    return translate(text, language)


def to_english(text):
    """What the user typed -> English, so the bot understands it."""
    if not text or text.isascii() and len(text.split()) <= 2:
        return text   # short plain-letter messages (names, numbers, 'yes') stay as they are
    return translate(text, "en")
