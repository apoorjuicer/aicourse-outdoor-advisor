"""Outdoor plan advisor: checks your plan against live Singapore weather."""
from datetime import datetime

from advisor import AdvisorError, extract_plan, give_advice
from weather import (SG_TIME, WeatherError, fetch_forecasts, label,
                     pick_forecast, region_outlook, show_time)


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
    if plan["time"] < datetime.now(SG_TIME):
        return "That time has already passed. Please give a later time."
    return None


def advise(plan):
    """Check one plan against the forecast and return the reply to show."""
    problem = find_problem(plan)
    if problem:
        return problem

    two_hour, full_day = fetch_forecasts()
    forecast = pick_forecast(plan["area"], plan["time"], two_hour, full_day)
    if forecast is None:
        covered = label(full_day["general"]["validPeriod"])
        return f"That time isn't covered yet. The forecast only covers {covered}."
    checking = f"Checking: {plan['activity']}, {plan['area']}, {show_time(plan['time'])}"
    advice = give_advice(plan, forecast, region_outlook(plan["area"], full_day))
    return checking + "\n" + advice


def main():
    """Keep asking for plans until the user types quit."""
    print("Outdoor plan advisor for Singapore")
    print('Try: "Run at Clementi at 5pm", then "what about 7pm?".')
    print('Type "quit" to stop.')
    plan = None  # the last plan, remembered so follow-up questions work
    while True:
        try:
            text = input("\nYour plan: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("quit", "exit"):
            break
        if not text:
            print("Please type a plan first.")
            continue
        try:
            plan = extract_plan(text, plan)
            print("\n" + advise(plan))
        except (AdvisorError, WeatherError) as error:
            print("\nSorry: " + str(error))
    print("\nGoodbye!")


if __name__ == "__main__":
    main()
