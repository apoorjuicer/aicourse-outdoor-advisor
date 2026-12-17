"""Web page for the Outdoor Plan Advisor. Run it with: streamlit run app.py"""
from datetime import datetime, time, timedelta
from html import escape

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from advisor import AdvisorError, extract_plan, give_advice
from planner import (PSI_CARE, RAIN_CHANCE_CARE, STATUS, UV_CARE, check_plan,
                     fetch_island, is_past, look_up_forecast, rate_forecast)
from weather import AREA_TO_REGION, SG_TIME, WeatherError, fetch_hourly, show_time

ACTIVITIES = ["Running", "Cycling", "Walking the dog", "Swimming", "Picnic", "Hiking"]
DAYS_AHEAD = 4
COLORS = {"good": "#1E7B64", "care": "#D98E04", "avoid": "#B23A22", "unknown": "#7C8F9B"}
STYLE = """<style>
.block-container {padding-top: 1.6rem; max-width: 1500px;}
h1 {font-size: 2.2rem !important; padding-top: 0 !important;}
.verdict {display: flex; gap: 2rem; align-items: center; padding: 1.4rem 1.8rem; color: #FAFCFD;}
.verdict .word {font-family: 'Bricolage Grotesque', sans-serif; font-size: 3.2rem;
  font-weight: 800; line-height: 1; white-space: nowrap;}
.verdict .plan {font-weight: 600; font-size: 1.1rem;}
.verdict ul {margin: .4rem 0 0 0; padding-left: 1.1rem;}
.verdict.good {background: #1E7B64;} .verdict.avoid {background: #B23A22;}
.verdict.care {background: #F6B93B; color: #2B1E00;}
.card {background: #FAFCFD; border-top: 6px solid; padding: .9rem 1rem; min-height: 10.6rem;}
.card .name {font-size: .95rem; font-weight: 600; color: #3A5364;}
.card .value {font-family: 'Bricolage Grotesque', sans-serif; font-weight: 700;
  line-height: 1.15; margin: .25rem 0;}
.card .status {font-size: .95rem; color: #0F2A3D;}
[data-testid="stDeckGlJsonChart"] [class*="ctrl-group"] {display: none;}
</style>"""


@st.cache_data(ttl=600, show_spinner="Getting live weather...")
def load_island():
    """Fetch the island-wide data, and reuse it for 10 minutes."""
    return fetch_island()


@st.cache_data(ttl=1800, show_spinner=False)
def load_hourly(latitude, longitude):
    """Fetch one area's hourly data, and reuse it for 30 minutes."""
    return fetch_hourly(latitude, longitude)


def set_time(when):
    """Put a date and time into the controls, rounded down to the half hour."""
    st.session_state.date = when.date()
    st.session_state.time = time(when.hour, 30 if when.minute >= 30 else 0)


def set_defaults():
    """Give every control a starting value the first time the page opens."""
    if "area" not in st.session_state:
        st.session_state.activity = ACTIVITIES[0]
        st.session_state.area = "Bishan"
        st.session_state.note = None
        st.session_state.ask_ai = False
        st.session_state.advice = {}
        st.session_state.map_number = 0
        set_time(datetime.now(SG_TIME) + timedelta(minutes=30))


def current_plan():
    """Return the plan that the controls show right now."""
    when = datetime.combine(st.session_state.date, st.session_state.time, SG_TIME)
    return {"activity": st.session_state.activity or "Going out",
            "area": st.session_state.area, "time": when}


def read_typed_plan():
    """Use Gemini to turn the typed sentence into control values."""
    text = st.session_state.typed.strip()
    st.session_state.note = None
    if not text:
        st.session_state.note = "Type a plan first, or use the controls below."
        return
    try:
        plan = extract_plan(text, current_plan())
    except AdvisorError as error:
        st.session_state.note = f"{error} You can still use the controls below."
        return
    if not any(plan.values()):
        st.session_state.note = "I can only check outdoor plans. Try: run at Clementi at 5pm."
        return

    missing = [name for name, key in (("activity", "activity"), ("place", "area"),
                                      ("time", "time")) if not plan[key]]
    if plan["activity"]:
        st.session_state.activity = plan["activity"].capitalize()
    if plan["area"]:
        st.session_state.area = plan["area"]
    if plan["time"]:
        last_day = datetime.now(SG_TIME).date() + timedelta(days=DAYS_AHEAD)
        if plan["time"].date() > last_day or is_past(plan["time"]):
            st.session_state.note = (f"I can check from now until {last_day:%a %d %b}, "
                                     "so I left the time as it was.")
            return
        set_time(plan["time"])
    if missing:
        st.session_state.note = ("I couldn't tell the " + " or ".join(missing)
                                 + ", so please check it below.")
    st.session_state.ask_ai = not missing


def pick_from_map():
    """Use the area that was clicked on the map."""
    picked = st.session_state[f"map_{st.session_state.map_number}"]
    clicked = picked.selection.objects.get("areas", [])
    if clicked:
        st.session_state.area = clicked[0]["area"]
        # A new number redraws the map, so no dot stays selected or faded.
        st.session_state.map_number += 1


def ask_for_advice():
    """Remember that the user wants Gemini to explain the verdict."""
    st.session_state.ask_ai = True


def show_controls():
    """Draw the inputs: a typed plan, or location, date and time controls."""
    with st.form("typed_plan", border=False):
        st.text_input("Type your plan", key="typed",
                      placeholder="take my dog out at jurong lake gardens, 7pm")
        st.form_submit_button("Check my plan", on_click=read_typed_plan,
                              type="primary", width="stretch")
    if st.session_state.note:
        st.info(st.session_state.note)
    today = datetime.now(SG_TIME).date()
    options = ACTIVITIES.copy()
    if st.session_state.activity and st.session_state.activity not in options:
        options.append(st.session_state.activity)
    st.markdown("**Or choose it yourself**")
    st.selectbox("Activity", options, key="activity", accept_new_options=True)
    st.selectbox("Location", sorted(AREA_TO_REGION), key="area",
                 help="You can also click a dot on the map.")
    st.date_input("Date", key="date", min_value=today, format="DD/MM/YYYY",
                  max_value=today + timedelta(days=DAYS_AHEAD))
    st.slider("Time", time(0, 0), time(23, 30), key="time", format="h:mm A",
              step=timedelta(minutes=30))


def show_verdict(plan, result):
    """Draw the big recommendation with the reasons behind it."""
    worries = [item for item in result["conditions"] if item["level"] in ("care", "avoid")]
    shown = worries or [item for item in result["conditions"] if item["reason"]]
    reasons = "".join(f"<li>{escape(item['reason'])}</li>" for item in shown)
    if result["better_time"]:
        reasons += f"<li><b>Better time: {escape(result['better_time'])}</b></li>"
    title = f"{plan['activity']}, {plan['area']}, {show_time(plan['time'])}"
    st.html(f"<div class='verdict {result['level']}'>"
            f"<div class='word'>{escape(result['verdict'])}</div>"
            f"<div><div class='plan'>{escape(title)}</div><ul>{reasons}</ul></div></div>")


def show_cards(result):
    """Draw one card for each condition, with its rating in words and colour."""
    for column, item in zip(st.columns(4), result["conditions"]):
        length = len(item["value"])
        size = "2.3rem" if length <= 8 else "1.5rem" if length <= 28 else "1.2rem"
        status = item["band"]
        if item["name"] != "Forecast" and item["level"] in ("care", "avoid"):
            status = f"{item['band']}: {STATUS[item['level']].lower()}"
        column.html(f"<div class='card' style='border-color:{COLORS[item['level']]}'>"
                    f"<div class='name'>{escape(item['name'])}</div>"
                    f"<div class='value' style='font-size:{size}'>{escape(item['value'])}</div>"
                    f"<div class='status'>{escape(status)}</div></div>")


def show_advice(plan, result):
    """Show Gemini's explanation, asking for it only when the user wants it."""
    plan_id = (plan["activity"], plan["area"], plan["time"], result["verdict"])
    if st.session_state.ask_ai:
        st.session_state.ask_ai = False
        try:
            with st.spinner("Asking Gemini..."):
                st.session_state.advice = {"for": plan_id, "text": give_advice(plan, result)}
        except AdvisorError as error:
            st.warning(f"{error} The verdict above still works without it.")
    with st.container(border=True):
        if st.session_state.advice.get("for") == plan_id:
            st.markdown("**Advice from Gemini**")
            st.markdown(st.session_state.advice["text"].replace("\n", "\n\n"))
        else:
            st.button("Ask Gemini what this means for my plan", on_click=ask_for_advice)


def show_map(plan, island):
    """Draw every area, coloured by the official forecast at the chosen time."""
    rows = []
    for area, (latitude, longitude) in island["places"].items():
        if area not in AREA_TO_REGION:
            continue
        rated = rate_forecast(look_up_forecast(area, plan["time"], island))
        color = COLORS[rated["level"]].lstrip("#")
        rows.append({"area": area, "lat": latitude, "lon": longitude,
                     "forecast": rated["value"], "status": STATUS[rated["level"]],
                     "color": [int(color[i:i + 2], 16) for i in (0, 2, 4)] + [215]})
    chosen = [row for row in rows if row["area"] == plan["area"]]
    dots = pdk.Layer("ScatterplotLayer", id="areas", data=rows, pickable=True,
                     get_position=["lon", "lat"], get_fill_color="color",
                     get_radius=750, radius_min_pixels=6)
    ring = pdk.Layer("ScatterplotLayer", id="chosen", data=chosen, filled=False, stroked=True,
                     get_position=["lon", "lat"], get_line_color=[15, 42, 61],
                     get_radius=1250, radius_min_pixels=11, line_width_min_pixels=4)
    # The zoom is fixed, so scrolling the page over the map can't lose the dots.
    view = pdk.ViewState(latitude=1.345, longitude=103.83, zoom=9.45,
                         min_zoom=9.45, max_zoom=9.45)
    st.markdown("**Forecast by area** (click a dot to choose it)")
    st.pydeck_chart(pdk.Deck(layers=[dots, ring], initial_view_state=view, map_style=None,
                             tooltip={"text": "{area}\n{forecast}\n{status}"}),
                    key=f"map_{st.session_state.map_number}", on_select=pick_from_map, height=400)
    st.caption("Green: dry. Amber: rain, or rain due soon. Red: thundery or heavy rain.")


def show_chart(title, column, limit, plan, hourly):
    """Draw one bar for each hour of the day, with the chosen hour picked out."""
    rows = []
    for row in hourly:
        start = row["time"] - timedelta(hours=1)  # the stamp is the end of the hour
        if start.date() == plan["time"].date() and 6 <= start.hour <= 22:
            chosen = start.hour == plan["time"].hour
            rows.append({"order": start.hour, "Hour": f"{start.hour % 12 or 12} {start:%p}",
                         title: row[column], "Chosen": "Your time" if chosen else "Other hours"})
    if not any(row[title] is not None for row in rows):
        st.caption(f"{title}: no hourly data right now.")
        return
    data = pd.DataFrame(rows)
    bars = alt.Chart(data).mark_bar().encode(
        x=alt.X("Hour:N", sort=alt.SortField("order"), title=None,
                axis=alt.Axis(labelAngle=0, labelOverlap=True)),
        y=alt.Y(f"{title}:Q", title=None),
        color=alt.Color("Chosen:N", legend=None, scale=alt.Scale(
            domain=["Your time", "Other hours"], range=["#1F5680", "#A9C4D3"])),
        tooltip=["Hour", title])
    line = alt.Chart(pd.DataFrame({"y": [limit]})).mark_rule(
        color="#B23A22", strokeDash=[5, 4]).encode(y="y:Q")
    st.markdown(f"**{title}** (dashed line: take care from {limit})")
    st.altair_chart((bars + line).properties(height=165), width="stretch")


def main():
    """Draw the whole page."""
    st.set_page_config(page_title="Outdoor Plan Advisor", layout="wide",
                       page_icon=":material/partly_cloudy_day:")
    st.html(STYLE)
    set_defaults()
    st.title("Outdoor Plan Advisor")

    left, right = st.columns([1, 2.6], gap="large")
    with left:
        show_controls()
    plan = current_plan()
    with right:
        if is_past(plan["time"]):
            st.warning("That time has already passed. Please choose a later time.")
            return
        try:
            island = load_island()
        except WeatherError as error:
            st.error(f"{error}")
            return
        hourly = load_hourly(*island["places"][plan["area"]])
        result = check_plan(plan["area"], plan["time"], island, hourly)
        if result is None:
            st.warning("There is no forecast for that time yet. Please choose an earlier day.")
            return
        show_verdict(plan, result)
        show_cards(result)
        show_advice(plan, result)
        map_side, chart_side = st.columns([1.15, 1], gap="large")
        with map_side:
            show_map(plan, island)
        with chart_side:
            show_chart("Chance of rain (%)", "rain_chance", RAIN_CHANCE_CARE, plan, hourly)
            show_chart("UV index", "uv", UV_CARE, plan, hourly)
        notes = []
        if result["feels_like"] is not None:
            notes.append(f"Feels like {round(result['feels_like'])}°C.")
        if result["early"]:
            notes.append("Early outlook for the whole day, so check again nearer the time.")
        st.caption(" ".join(notes + [
            "Forecast and PSI: data.gov.sg. Chance of rain, UV and feels-like: Open-Meteo.com.",
            f"PSI needs care from {PSI_CARE}."]))


try:
    main()
except Exception:  # safety net: odd data must never show a crash to the user
    st.error("Something unexpected went wrong. Please refresh the page and try again.")
