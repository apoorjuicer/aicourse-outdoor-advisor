"""Outdoor plan advisor: checks your plan against live Singapore weather."""
from datetime import datetime, timedelta

from advisor import AdvisorError, extract_plan, give_advice
from weather import (SG_TIME, WeatherError, fetch_daily_outlook, fetch_forecasts,
                     fetch_psi, find_rain_soon, pick_forecast, psi_band,
                     region_outlook, show_time)

HELP_TEXT = """I check outdoor plans in Singapore against live weather and air quality.

Tell me what, where and when:
  Run at Clementi at 5pm
  Take my dog out at Jurong Lake Gardens at 7pm

Then ask follow-ups about the same plan:
  what about 8pm?
  how about Bishan instead?

You get a verdict (Go, Risky or Don't go), the reason and an alternative.

I can't:
  - look further ahead than about 4 days
  - remember more than your last plan

Commands: help, quit"""


def describe(plan):
    """Write the known parts of a plan as one short line."""
    when = show_time(plan["time"]) if plan["time"] else None
    return ", ".join(part for part in (plan["activity"], plan["area"], when) if part)


def off_topic_reply(plan):
    """Return the reply for a message that isn't about an outdoor plan."""
    reply = ("I can only check outdoor plans. Tell me what, where and when,"
             ' or type "help".')
    if plan:
        reply += "\nYour last plan was: " + describe(plan)
    return reply


def find_problem(plan):
    """Return a message if a detail is missing or in the past, else None."""
    missing = []
    if not plan["activity"]:
        missing.append("what you want to do")
    if plan["area"] is None:
        missing.append("where in Singapore")
    if plan["time"] is None:
        missing.append("what time")
    if missing:
        return "I still need to know " + " and ".join(missing) + "."
    # Allow 10 minutes, so a plan for "now" isn't rejected while Gemini replies.
    if plan["time"] < datetime.now(SG_TIME) - timedelta(minutes=10):
        return "That time has already passed. Please give a later time."
    return None


def air_quality(psi):
    """Write the air quality line, with extra care advice when it is hazy."""
    if psi is None:
        return "Air quality: not available right now"
    line = f"Air quality now: PSI {psi} ({psi_band(psi)})"
    if psi > 100:
        line += (". Children, the elderly, pregnant women and anyone with heart"
                 " or lung disease should take extra care.")
    return line


def advise(plan):
    """Check one plan against the forecast and return the reply to show."""
    problem = find_problem(plan)
    if problem:
        return problem

    two_hour, full_day = fetch_forecasts()
    forecast = pick_forecast(plan["area"], plan["time"], two_hour, full_day)
    if forecast is None:
        return advise_later_day(plan)
    psi = fetch_psi(plan["area"])
    rain_soon = find_rain_soon(plan["area"], plan["time"], two_hour, full_day)
    outlook = region_outlook(plan["area"], full_day)
    advice = give_advice(plan, forecast, outlook, psi, rain_soon)
    return "\n".join(["Checking: " + describe(plan), air_quality(psi), advice])


def advise_later_day(plan):
    """Advise on a plan up to 4 days ahead, using the whole-day forecasts."""
    days = fetch_daily_outlook()
    date = f"{plan['time']:%Y-%m-%d}"
    forecast = next((day for day in days if day["date"] == date), None)
    if forecast is None:
        return "That's too far ahead. I can only see about 4 days into the future."
    # No PSI here: today's air quality says nothing about a later day.
    advice = give_advice(plan, forecast, days, None)
    note = "Early outlook for the whole day, so check again nearer the time."
    return "\n".join(["Checking: " + describe(plan), note, advice])


def main():
    """Keep asking for plans until the user types quit."""
    print("Outdoor plan advisor for Singapore")
    print('Try: "Run at Clementi at 5pm", then "what about 7pm?".')
    print('Type "help" to see what I can do, or "quit" to stop.')
    plan = None  # the last plan, remembered so follow-up questions work
    while True:
        try:
            text = input("\nYour plan: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("quit", "exit"):
            break
        if text.lower() in ("help", "?"):
            print("\n" + HELP_TEXT)
            continue
        if not text:
            print("Please type a plan first.")
            continue
        try:
            new_plan = extract_plan(text, plan)
            if not any(new_plan.values()):  # no plan in the message: keep the old one
                print("\n" + off_topic_reply(plan))
                continue
            plan = new_plan
            print("\n" + advise(plan))
        except (AdvisorError, WeatherError) as error:
            print("\nSorry: " + str(error))
        except KeyboardInterrupt:  # Ctrl+C while waiting for a reply
            break
        except Exception:  # safety net: odd data must never crash the app
            print("\nSorry: something unexpected went wrong. Please try again.")
    print("\nGoodbye!")


if __name__ == "__main__":
    main()
