# ai_promo.py
# Writes a short, catchy sponsored message with Groq through LangChain (LCEL).
# If there is no GROQ_API_KEY in .env, or anything goes wrong,
# it falls back to a simple message - so the bot never breaks because of AI.

import os
from dotenv import load_dotenv

load_dotenv()

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Remember messages we already wrote so we don't call the AI every time
promo_cache = {}


def simple_promo(venue_name, campaign, offer):
    return "✨ " + venue_name + " — " + campaign + ": " + offer


def write_promo(venue_name, campaign, offer):

    key = venue_name + "|" + campaign + "|" + offer

    if key in promo_cache:
        return promo_cache[key]

    if not os.getenv("GROQ_API_KEY"):
        return simple_promo(venue_name, campaign, offer)

    try:
        from langchain_groq import ChatGroq
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import StrOutputParser

        prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                "You write short promotional messages for a Telegram bot "
                "about nightlife in Baku. Maximum 2 sentences and 1-2 emojis. "
                "Only use the facts you are given. Do not invent prices, "
                "dates, phone numbers or extra offers."
            ),
            (
                "human",
                "Venue: {venue}\nCampaign: {campaign}\nOffer: {offer}\n"
                "Write the promotional message."
            )
        ])

        llm = ChatGroq(model=GROQ_MODEL, temperature=0.8)

        # LCEL chain: prompt -> model -> plain text
        chain = prompt | llm | StrOutputParser()

        message = chain.invoke({
            "venue": venue_name,
            "campaign": campaign,
            "offer": offer
        }).strip()

        promo_cache[key] = message
        return message

    except Exception as error:
        print("AI promo failed, using simple message:", error)
        return simple_promo(venue_name, campaign, offer)
