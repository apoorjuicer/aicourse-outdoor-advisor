"""Gets live weather, air quality, rain chance and UV, and picks the right values."""
from datetime import datetime, timedelta, timezone

import requests

BASE_URL = "https://api-open.data.gov.sg/v2/real-time/api/"
HOURLY_URL = "https://api.open-meteo.com/v1/forecast"
SG_TIME = timezone(timedelta(hours=8))

# The 24-hour forecast only knows 5 regions, so each area is matched to one.
# This grouping is our own approximation, not an official list.
REGION_AREAS = {
    "north": ["Central Water Catchment", "Lim Chu Kang", "Mandai", "Seletar",
              "Sembawang", "Sungei Kadut", "Woodlands", "Yishun"],
    "south": ["Bukit Merah", "City", "Queenstown", "Sentosa",
              "Southern Islands", "Tanglin"],
    "east": ["Bedok", "Changi", "Hougang", "Marine Parade", "Pasir Ris",
             "Paya Lebar", "Pulau Tekong", "Pulau Ubin", "Punggol",
             "Sengkang", "Tampines"],
    "west": ["Boon Lay", "Bukit Batok", "Bukit Panjang", "Choa Chu Kang",
             "Clementi", "Jalan Bahar", "Jurong East", "Jurong Island",
             "Jurong West", "Pioneer", "Tengah", "Tuas", "Western Islands",
             "Western Water Catchment"],
    "central": ["Ang Mo Kio", "Bishan", "Bukit Timah", "Geylang", "Kallang",
                "Novena", "Serangoon", "Toa Payoh"],
}
# Flip it round for easy lookup: {"Bedok": "east", "Clementi": "west", ...}
AREA_TO_REGION = {area: region
                  for region, areas in REGION_AREAS.items()
                  for area in areas}


class WeatherError(Exception):
    """Raised when the weather service fails or sends back unusable data."""


def fetch_json(name):
    """Download one forecast from data.gov.sg and return its "data" part."""
    try:
        response = requests.get(BASE_URL + name, timeout=10)
        response.raise_for_status()
        return response.json()["data"]
    except (requests.RequestException, KeyError, TypeError) as error:
        raise WeatherError("Could not get the weather forecast. "
                           "Check your connection and try again.") from error


def fetch_forecasts():
    """Return the newest 2-hour forecast, 24-hour forecast and area positions."""
    try:
        two_hour = fetch_json("two-hr-forecast")
        full_day = fetch_json("twenty-four-hr-forecast")["records"][0]
        places = {area["name"]: (area["label_location"]["latitude"],
                                 area["label_location"]["longitude"])
                  for area in two_hour["area_metadata"]}
        return two_hour["items"][0], full_day, places
    except (KeyError, IndexError, TypeError) as error:
        raise WeatherError("The weather service sent back no forecast. "
                           "Try again in a few minutes.") from error


def fetch_daily_outlook():
    """Return one whole-day forecast for each of the next 4 days."""
    try:
        days = fetch_json("four-day-outlook")["records"][0]["forecasts"]
        outlook = []
        for day in days:
            date = datetime.fromisoformat(day["timestamp"])
            outlook.append({"date": f"{date:%Y-%m-%d}",
                            "place": "all of Singapore",
                            "period": f"whole day, {date:%a %d %b}",
                            "forecast": day["forecast"]["summary"]})
        return outlook
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise WeatherError("The weather service sent back no 4-day forecast. "
                           "Try again in a few minutes.") from error


def fetch_psi():
    """Return the current 24-hour PSI for each region, or {} if unavailable."""
    try:
        readings = fetch_json("psi")["items"][0]["readings"]["psi_twenty_four_hourly"]
        return {region: int(readings[region]) for region in REGION_AREAS}
    except (WeatherError, KeyError, IndexError, TypeError, ValueError):
        return {}  # air quality is an extra, so the app carries on without it


def fetch_hourly(latitude, longitude):
    """Return hourly rain chance, UV and feels-like for a spot, or [] if unavailable."""
    settings = {"latitude": latitude, "longitude": longitude,
                "hourly": "precipitation_probability,uv_index,apparent_temperature",
                "timezone": "Asia/Singapore", "forecast_days": 6}
    try:
        response = requests.get(HOURLY_URL, params=settings, timeout=10)
        response.raise_for_status()
        hourly = response.json()["hourly"]
        rows = zip(hourly["time"], hourly["precipitation_probability"],
                   hourly["uv_index"], hourly["apparent_temperature"])
        return [{"time": datetime.fromisoformat(time).replace(tzinfo=SG_TIME),
                 "rain_chance": rain, "uv": uv, "feels_like": feels}
                for time, rain, uv, feels in rows]
    except (requests.RequestException, KeyError, TypeError, ValueError):
        return []  # also an extra: the official forecast still works without it


def hour_at(hourly, when):
    """Return the hourly values that cover a time, or None values if missing."""
    # Open-Meteo stamps rain chance and UV at the END of the hour they describe,
    # so a plan at 11:00 or 11:30 needs the row stamped 12:00.
    stamp = when.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    for row in hourly:
        if row["time"] == stamp:
            return row
    return {"time": stamp, "rain_chance": None, "uv": None, "feels_like": None}


def psi_band(psi):
    """Return NEA's name for a PSI value."""
    for limit, name in ((50, "Good"), (100, "Moderate"), (200, "Unhealthy"),
                        (300, "Very unhealthy")):
        if psi <= limit:
            return name
    return "Hazardous"


def uv_band(uv):
    """Return NEA's name for a UV index value."""
    for limit, name in ((2, "Low"), (5, "Moderate"), (7, "High"), (10, "Very high")):
        if round(uv) <= limit:
            return name
    return "Extreme"


def covers(period, when):
    """Return True if the time falls inside a period's start and end."""
    start = datetime.fromisoformat(period["start"])
    end = datetime.fromisoformat(period["end"])
    return start <= when < end


def show_time(when):
    """Write a date and time as text like "Thu 17 Dec 6 PM"."""
    minutes = f":{when:%M}" if when.minute else ""
    return f"{when:%a %d %b} {when.hour % 12 or 12}{minutes} {when:%p}"


def label(period):
    """Write a period as text like "Thu 17 Dec 6 PM to Fri 18 Dec 6 AM"."""
    # Built from the dates because the service's own text can show the wrong day.
    start = datetime.fromisoformat(period["start"])
    end = datetime.fromisoformat(period["end"])
    return show_time(start) + " to " + show_time(end)


def pick_forecast(area, when, two_hour, full_day):
    """Return the forecast for an area and time, or None if not covered."""
    if covers(two_hour["valid_period"], when):
        for entry in two_hour["forecasts"]:
            if entry["area"] == area:
                return {"place": area,
                        "period": label(two_hour["valid_period"]),
                        "forecast": entry["forecast"]}

    region = AREA_TO_REGION[area]
    for period in full_day["periods"]:
        if covers(period["timePeriod"], when):
            return {"place": region + " region",
                    "period": label(period["timePeriod"]),
                    "forecast": period["regions"][region]["text"]}
    return None


def is_rainy(forecast):
    """Return True if a forecast text mentions any kind of rain."""
    words = ("rain", "shower", "drizzle", "thunder")
    return any(word in forecast.lower() for word in words)


def find_rain_soon(area, when, two_hour, full_day, hours=2):
    """Return when rain is due soon after a start time, or None if it isn't."""
    # The 2-hour forecast is more exact, so only look at what comes after it.
    looked_until = when
    if covers(two_hour["valid_period"], when):
        looked_until = datetime.fromisoformat(two_hour["valid_period"]["end"])

    for period in full_day["periods"]:
        start = datetime.fromisoformat(period["timePeriod"]["start"])
        end = datetime.fromisoformat(period["timePeriod"]["end"])
        forecast = period["regions"][AREA_TO_REGION[area]]["text"]
        rain_start = max(start, looked_until)
        if (is_rainy(forecast) and rain_start < end
                and when < rain_start <= when + timedelta(hours=hours)):
            minutes = int((rain_start - when).total_seconds() // 60)
            return {"forecast": forecast,
                    "rain_due_from": show_time(rain_start),
                    "dry_minutes_from_start": minutes}
    return None


# Runs only with "python weather.py", not when another file imports this one.
if __name__ == "__main__":
    try:
        now = datetime.now(SG_TIME)
        two_hour, full_day, places = fetch_forecasts()
        print("Clementi now:", pick_forecast("Clementi", now, two_hour, full_day))
        print("PSI now:", fetch_psi())
        print("This hour:", hour_at(fetch_hourly(*places["Clementi"]), now))
        print("Next days:")
        for item in fetch_daily_outlook():
            print(" -", item["period"], "->", item["forecast"])
    except WeatherError as error:
        print(error)
