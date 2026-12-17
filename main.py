"""Terminal version of the Outdoor Plan Advisor. The web page is in app.py."""
from advisor import AdvisorError, extract_plan, give_advice
from planner import check_plan, fetch_island, is_past
from weather import WeatherError, fetch_hourly, show_time

HELP_TEXT = """I check outdoor plans in Singapore against live weather, UV and air quality.

Tell me what, where and when:
  Run at Clementi at 5pm
  Take my dog out at Jurong Lake Gardens at 7pm

Then ask follow-ups about the same plan:
  what about 8pm?
  how about Bishan instead?

You get a verdict (Go, Risky or Don't go), the reasons and a tip.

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
    if is_past(plan["time"]):
        return "That time has already passed. Please give a later time."
    return None


def advise(plan):
    """Check one plan against live data and return the reply to show."""
    problem = find_problem(plan)
    if problem:
        return problem

    island = fetch_island()
    latitude, longitude = island["places"][plan["area"]]
    hourly = fetch_hourly(latitude, longitude)
    result = check_plan(plan["area"], plan["time"], island, hourly)
    if result is None:
        return "That's too far ahead. I can only see about 4 days into the future."

    lines = ["Checking: " + describe(plan)]
    for item in result["conditions"]:
        lines.append(f"  {item['name']}: {item['value']} ({item['band']})")
    if result["early"]:
        lines.append("Early outlook, so check again nearer the time.")
    lines.append("Verdict: " + result["verdict"])
    lines.append(give_advice(plan, result))
    return "\n".join(lines)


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
