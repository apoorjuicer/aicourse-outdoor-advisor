"""Decides the verdict: rates each condition, and the worst rating wins."""
from datetime import datetime, timedelta

from weather import (AREA_TO_REGION, SG_TIME, WeatherError, fetch_daily_outlook,
                     fetch_forecasts, fetch_psi, find_rain_soon, hour_at, is_rainy,
                     pick_forecast, psi_band, show_time, uv_band)

VERDICTS = {"good": "Go", "care": "Risky", "avoid": "Don't go"}

# My limits for when a condition needs care. Change them here.
RAIN_CHANCE_CARE = 60  # percent
UV_CARE = 8            # NEA advises extra sun protection from 8
PSI_CARE = 101         # NEA's "Unhealthy" band starts here
PSI_AVOID = 201        # NEA's "Very unhealthy" band starts here

STATUS = {"good": "Good", "care": "Take care", "avoid": "Avoid", "unknown": "No data"}

# The 4-day outlook says things like "Late morning and early afternoon showers".
# Longer phrases come first, so "late morning" isn't read as the whole morning.
DAY_PARTS = {"late morning": range(9, 12), "early afternoon": range(12, 15),
             "late afternoon": range(15, 18), "morning": range(6, 12),
             "afternoon": range(12, 18), "evening": range(18, 21),
             "night": list(range(18, 24)) + list(range(6))}


def fetch_island():
    """Collect everything that is the same for every area, in one dictionary."""
    two_hour, full_day, places = fetch_forecasts()
    try:
        days = fetch_daily_outlook()
    except WeatherError:
        days = []  # plans for today still work without the later days
    return {"two_hour": two_hour, "full_day": full_day, "places": places,
            "days": days, "psi": fetch_psi()}


def is_past(when):
    """Return True if a time is gone (30 minutes' grace, for plans made "now")."""
    return when < datetime.now(SG_TIME) - timedelta(minutes=30)


def rains_at(summary, hour):
    """Return True if a whole-day summary puts rain at this hour of the day."""
    if not is_rainy(summary):
        return False
    text = summary.lower()
    parts = []
    for words, hours in DAY_PARTS.items():
        if words in text:
            parts.append(hours)
            text = text.replace(words, "")
    return not parts or any(hour in hours for hours in parts)


def look_up_forecast(area, when, island):
    """Return the most exact official forecast for a plan, or None if too far ahead."""
    forecast = pick_forecast(area, when, island["two_hour"], island["full_day"])
    if forecast:
        rain_soon = find_rain_soon(area, when, island["two_hour"], island["full_day"])
        return {**forecast, "early": False, "rainy": is_rainy(forecast["forecast"]),
                "rain_soon": rain_soon and rain_soon["rain_due_from"]}

    day = next((day for day in island["days"] if day["date"] == f"{when:%Y-%m-%d}"), None)
    if day is None:
        return None
    rainy = rains_at(day["forecast"], when.hour)
    later = [when + timedelta(hours=hours) for hours in (1, 2)]
    rain_soon = None
    if not rainy:
        rain_soon = next((show_time(time.replace(minute=0)) for time in later
                          if rains_at(day["forecast"], time.hour)), None)
    return {**day, "early": True, "rainy": rainy, "rain_soon": rain_soon}


def rate_forecast(forecast):
    """Rate the official forecast as good, care or avoid."""
    text = forecast["forecast"]
    stormy = any(word in text.lower() for word in ("thunder", "heavy"))
    if forecast["rainy"]:
        level = "avoid" if stormy else "care"
        reason = f"{text} forecast, {forecast['period']}"
    elif forecast["rain_soon"]:
        level = "care"
        reason = f"It starts dry, but rain is due from {forecast['rain_soon']}"
    elif is_rainy(text):  # such as "Afternoon thundery showers" for a 7 PM plan
        level = "good"
        reason = f"Official forecast is dry at this time (its rain is at another time: {text})"
    else:
        level = "good"
        reason = f"No rain in the official forecast at this time: {text}"
    band = "Dry at your time" if level == "good" and is_rainy(text) else STATUS[level]
    return {"name": "Forecast", "value": text, "band": band,
            "level": level, "reason": reason}


def rate_air(forecast, psi):
    """Rate the PSI. For a later day, show the latest reading but don't count it."""
    name = "Air quality (PSI)"
    if psi is not None and forecast["early"]:
        return {"name": name, "value": str(psi), "band": f"{psi_band(psi)} now, not a forecast",
                "level": "unknown", "reason": None}
    return rate_number(name, psi, str(psi), None if psi is None else psi_band(psi),
                       PSI_CARE, PSI_AVOID)


def rate_number(name, value, shown, band, care, avoid=None):
    """Rate one number against its limits, or mark it as having no data."""
    if value is None:
        return {"name": name, "value": "No data", "band": "Not used",
                "level": "unknown", "reason": None}
    level = "good"
    if avoid is not None and value >= avoid:
        level = "avoid"
    elif value >= care:
        level = "care"
    return {"name": name, "value": shown, "band": band, "level": level,
            "reason": f"{name}: {shown} ({band.lower()})"}


def rate_conditions(area, forecast, hour, psi):
    """Rate all four conditions for one area and time."""
    rain, uv = hour["rain_chance"], hour["uv"]
    rain_band = None
    if rain is not None:
        rain_band = "High" if rain >= 60 else "Medium" if rain >= 30 else "Low"
    return [
        rate_forecast(forecast),
        rate_number("Chance of rain", rain, f"{rain}%", rain_band, RAIN_CHANCE_CARE),
        rate_number("UV index", uv if uv is None else round(uv),
                    "" if uv is None else str(round(uv)),
                    None if uv is None else uv_band(uv), UV_CARE),
        rate_air(forecast, psi.get(AREA_TO_REGION[area])),
    ]


def worst_level(conditions):
    """Return the worst rating: one bad condition is enough to spoil a plan."""
    levels = [item["level"] for item in conditions]
    return next((level for level in ("avoid", "care") if level in levels), "good")


def assess(area, when, island, hourly):
    """Return the ratings and verdict for an area and time, or None if too far ahead."""
    forecast = look_up_forecast(area, when, island)
    if forecast is None:
        return None
    hour = hour_at(hourly, when)
    conditions = rate_conditions(area, forecast, hour, island["psi"])
    level = worst_level(conditions)
    return {"verdict": VERDICTS[level], "level": level, "conditions": conditions,
            "early": forecast["early"], "feels_like": hour["feels_like"],
            "better_time": None}


def find_better_time(area, when, island, hourly):
    """Return the nearest daytime hour within a day that gets a "Go", or None."""
    hours = sorted(range(-12, 25), key=abs)
    for gap in hours:
        time = when.replace(minute=0) + timedelta(hours=gap)
        if gap == 0 or is_past(time) or not 6 <= time.hour <= 21:
            continue
        result = assess(area, time, island, hourly)
        if result and result["level"] == "good":
            return show_time(time)
    return None


def check_plan(area, when, island, hourly):
    """Assess a plan and, if it isn't a "Go", find a better time for it."""
    result = assess(area, when, island, hourly)
    if result and result["level"] != "good":
        result["better_time"] = find_better_time(area, when, island, hourly)
    return result
