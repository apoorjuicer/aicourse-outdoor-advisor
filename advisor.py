"""Talks to Gemini: reads the user's plan, then gives advice on it."""
import json
import os
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

from weather import AREA_TO_REGION, SG_TIME

# Tried in order. If one is busy or out of free quota, the next is used.
MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]

EXTRACT_PROMPT = f"""You read outdoor plans in Singapore and pull out the details.
Reply only in JSON with exactly these keys:
- "activity": what the user wants to do, or null
- "area": one name copied exactly from the area list, or null
- "time": start time like 2026-12-17T20:00:00+08:00, or null

Rules:
- Use the current time given to work out words like "tonight" or "tomorrow 7am".
- If the user names a landmark, choose the area it is in.
- If the place or the time is missing or vague (such as "later"), use null.
  Never guess.

Area list: {", ".join(sorted(AREA_TO_REGION))}"""

ADVISOR_PROMPT = """You are an outdoor plan advisor for people in Singapore.
Use ONLY the forecast data provided. Never add weather facts of your own.

Choose one verdict:
- "Don't go": thundery showers or heavy rain, and the activity is outdoors
- "Risky": any other rain or showers
- "Go": no rain in the forecast

Reply in plain text with exactly these three lines:
Verdict: Go, Risky or Don't go
Reason: one sentence that quotes the forecast and its period
Alternative: one sentence. If the verdict is "Go", give one useful tip.
Otherwise suggest a drier upcoming period from the data, or an indoor option
if there is none."""


class AdvisorError(Exception):
    """Raised when Gemini fails or sends back an unusable reply."""


def ask(prompt, system, json_mode=False):
    """Send one prompt to Gemini and return its reply as text."""
    load_dotenv()
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        raise AdvisorError("No API key found. Add GOOGLE_API_KEY to your .env file.")

    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=0.2,
        max_output_tokens=2000,
        response_mime_type="application/json" if json_mode else "text/plain",
    )
    client = genai.Client(api_key=key)
    last_error = None
    for model in MODELS:
        try:
            response = client.models.generate_content(
                model=model, contents=prompt, config=config)
            if response.text and response.text.strip():
                return response.text.strip()
        except Exception as error:  # any failure: remember it, try the next model
            last_error = error

    code = getattr(last_error, "code", None)
    if code in (400, 401, 403):
        message = "Gemini rejected the request. Check the API key in your .env file."
    elif code == 429:
        message = "The free Gemini limit is used up. Wait a minute and try again."
    elif last_error is None:
        message = "Gemini sent back an empty reply. Please try again."
    else:
        message = "Could not reach Gemini. Check your connection and try again."
    raise AdvisorError(message) from last_error


def extract_plan(text):
    """Turn the user's words into a dictionary of activity, area and time."""
    now = datetime.now(SG_TIME)
    prompt = f"Current time: {now:%A} {now.isoformat(timespec='minutes')}\nPlan: {text}"
    try:
        plan = json.loads(ask(prompt, EXTRACT_PROMPT, json_mode=True))
        activity, area, when = plan.get("activity"), plan.get("area"), plan.get("time")
    except (ValueError, AttributeError) as error:
        raise AdvisorError("Gemini's reply could not be read. Please try again.") from error

    # Check Gemini's answer instead of trusting it.
    if not isinstance(area, str) or area not in AREA_TO_REGION:
        area = None
    try:
        when = datetime.fromisoformat(when)
        if when.tzinfo is None:
            when = when.replace(tzinfo=SG_TIME)
    except (TypeError, ValueError):
        when = None
    return {"activity": activity, "area": area, "time": when}


def give_advice(plan, forecast, outlook):
    """Ask Gemini for a verdict based only on the forecast we looked up."""
    data = {
        "activity": plan["activity"],
        "area": plan["area"],
        "planned_time": plan["time"].strftime("%A %d %B, %I:%M %p"),
        "forecast_for_planned_time": forecast,
        "upcoming_periods": outlook,
    }
    return ask(json.dumps(data, indent=2), ADVISOR_PROMPT)
