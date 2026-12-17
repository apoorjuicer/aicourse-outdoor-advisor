"""Talks to Gemini: reads the user's plan, then gives advice on it."""
import json
import os
import time
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

from weather import AREA_TO_REGION, SG_TIME

# Tried in order. If one is busy or out of free quota, the next is used.
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

EXTRACT_PROMPT = f"""You read outdoor plans in Singapore and pull out the details.
Reply only in JSON with exactly these keys:
- "activity": what the user wants to do in a few words, or null
- "area": one name copied exactly from the area list, or null
- "time": start time like 2026-12-17T20:00:00+08:00, or null
- "follow_up": true if the message answers a question about the previous plan
  or changes part of it, false if it is a new plan or there is no previous plan

Rules:
- Use the current time given to work out words like "tonight" or "tomorrow 7am".
- If the user names a landmark, choose the area it is in.
- If the place or the time is missing or vague (such as "later"), use null.
  Never guess.
- Only report details the new message gives. Do not copy them from the previous
  plan. Use null for the rest.
- In a follow-up, work out words like "an hour later" from the previous time.

Area list: {", ".join(sorted(AREA_TO_REGION))}"""

ADVISOR_PROMPT = """You are an outdoor plan advisor for people in Singapore.
The app has already checked live data and decided the verdict. Your job is to
explain it. Never change the verdict or disagree with it.
Use ONLY the data provided. Never add weather, UV or air quality facts of your own.

Sound like a friendly local: warm, natural and upbeat, and talk about the user's
own activity. Write times the way people say them, such as "from noon to 6 PM".
Don't use quotation marks, emojis or slang, and never make bad weather sound
better than it is. Never ask how long the activity takes.

Reply in plain text with exactly these two lines:
Why: one or two sentences on what the main reasons mean for this activity.
Tip: one or two sentences. If the verdict is "Go", give one useful tip for this
activity. Otherwise suggest the better_time if there is one, or an indoor option
if there isn't."""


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
    codes = []  # error number of each failed try (None if there was no number)
    for attempt in range(2):
        if attempt > 0:
            time.sleep(3)  # most busy errors clear up within seconds
        for model in MODELS:
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt, config=config)
                if response.text and response.text.strip():
                    return response.text.strip()
                codes.append("empty")
            except Exception as error:  # any failure: note it, try the next model
                codes.append(getattr(error, "code", None))
    raise AdvisorError(explain_failure(codes))


def explain_failure(codes):
    """Turn the error numbers from every try into one clear message."""
    if 401 in codes or 403 in codes or 400 in codes:
        return "Gemini rejected the request. Check the API key in your .env file."
    if 429 in codes:
        return "The free Gemini limit is used up. Wait a minute and try again."
    if 500 in codes or 503 in codes:
        return "Gemini is busy right now. Please try again in a moment."
    if 404 in codes:
        return "The Gemini model was not found. Check MODELS in advisor.py."
    if "empty" in codes:
        return "Gemini sent back an empty reply. Please try again."
    return "Could not reach Gemini. Check your connection and try again."


def extract_plan(text, previous=None):
    """Turn the user's words into a plan, filling gaps from the previous one."""
    now = datetime.now(SG_TIME)
    prompt = (f"Current time: {now:%A} {now.isoformat(timespec='minutes')}\n"
              f"Previous plan: {json.dumps(previous, default=str)}\n"
              f"New message: {text}")
    try:
        reply = json.loads(ask(prompt, EXTRACT_PROMPT, json_mode=True))
        activity, area, when = reply.get("activity"), reply.get("area"), reply.get("time")
        follow_up = reply.get("follow_up") is True
    except (ValueError, AttributeError) as error:
        raise AdvisorError("Gemini's reply could not be read. Please try again.") from error

    # Check Gemini's answer instead of trusting it.
    if not isinstance(activity, str):
        activity = None
    if not isinstance(area, str) or area not in AREA_TO_REGION:
        area = None
    try:
        when = datetime.fromisoformat(when)
        if when.tzinfo is None:
            when = when.replace(tzinfo=SG_TIME)
    except (TypeError, ValueError):
        when = None
    plan = {"activity": activity, "area": area, "time": when}

    # Memory: a follow-up keeps any old detail that the new message didn't give.
    # It must change something, so "i like dog food" doesn't repeat the old plan.
    if previous and follow_up:
        new_activity = activity and activity.lower() != str(previous["activity"]).lower()
        if not (area or when or new_activity):
            return {"activity": None, "area": None, "time": None}
        for key in plan:
            plan[key] = plan[key] or previous[key]
    return plan


def give_advice(plan, result):
    """Ask Gemini to explain a verdict, using only the data we looked up."""
    data = {
        "activity": plan["activity"],
        "area": plan["area"],
        "planned_time": plan["time"].strftime("%A %d %B, %I:%M %p"),
        "verdict": result["verdict"],
        "reasons": [item["reason"] for item in result["conditions"] if item["reason"]],
        "better_time": result["better_time"],
    }
    return ask(json.dumps(data, indent=2), ADVISOR_PROMPT)


# Runs only with "python advisor.py": checks that your key can use each model.
if __name__ == "__main__":
    load_dotenv()
    test_client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    for name in MODELS:
        try:
            test_client.models.generate_content(model=name, contents="Say hi")
            print(name, "-> works")
        except Exception as error:
            print(name, "-> failed:", getattr(error, "code", None) or error)
