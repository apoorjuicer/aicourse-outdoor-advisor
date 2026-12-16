"""Outdoor plan advisor: checks your plan against live Singapore weather."""
from datetime import datetime

from advisor import AdvisorError, extract_plan, give_advice
from weather import (SG_TIME, WeatherError, fetch_forecasts, label,
                     pick_forecast, region_outlook)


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
        return ("I still need to know " + " and ".join(missing)
                + ". Please type the whole plan again.")
    if plan["time"] < datetime.now(SG_TIME):
        return "That time has already passed. Please give a later time."
    return None


def advise(text):
    """Run every step for one plan and return the reply to show the user."""
    plan = extract_plan(text)
    problem = find_problem(plan)
    if problem:
        return problem

    two_hour, full_day = fetch_forecasts()
    forecast = pick_forecast(plan["area"], plan["time"], two_hour, full_day)
    if forecast is None:
        covered = label(full_day["general"]["validPeriod"])
        return f"That time isn't covered yet. The forecast only covers {covered}."
    return give_advice(plan, forecast, region_outlook(plan["area"], full_day))


def main():
    """Keep asking for plans until the user types quit."""
    print("Outdoor plan advisor for Singapore")
    print('Try: "Run at Clementi at 5pm". Type "quit" to stop.')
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
            print("\n" + advise(text))
        except (AdvisorError, WeatherError) as error:
            print("\nSorry: " + str(error))
    print("\nGoodbye!")


if __name__ == "__main__":
    main()
