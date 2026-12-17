# Outdoor Plan Advisor

An interactive dashboard that tells you whether your outdoor plan in Singapore is a good idea, using live weather, UV, air quality and Google Gemini. It is for anyone in Singapore planning a run, a ride, a picnic or any other outdoor activity.

## Problem Statement

A weather app shows you a forecast, but you still have to find the right area and time, then decide what it means for your plan. This app checks the conditions for your exact plan and gives you one clear recommendation, the reasons behind it and a better time if there is one. This is useful in Singapore, where showers can affect one area or time of day and not another.

## Technology Stack

- **Language:** Python 3.11 or later
- **AI:** Google Gemini API, through `google-genai`
- **Dashboard:** Streamlit, with `pydeck` for the map and `altair` for the charts
- **Live data (no keys needed):**
  - data.gov.sg: official 2-hour, 24-hour and 4-day forecasts, and air quality (PSI)
  - [Open-Meteo](https://open-meteo.com/): hourly chance of rain, UV index and feels-like temperature (CC BY 4.0)
- **Other libraries:** `requests`, `pandas`, `python-dotenv`

| File | What it does |
|---|---|
| `app.py` | The dashboard: controls, map, charts and recommendation |
| `planner.py` | Rates each condition and decides the verdict |
| `advisor.py` | Holds the system prompts and makes the Gemini calls |
| `weather.py` | Fetches the live data and picks the values that match the plan |
| `main.py` | A simple terminal version that uses the same rules |

### How it decides

Each condition is rated, and the worst rating decides the verdict.

| Condition | Take care (Risky) | Avoid (Don't go) |
|---|---|---|
| Official forecast | Rain, or rain due within 2 hours | Thundery showers or heavy rain |
| Chance of rain | 60% or more | - |
| UV index | 8 or more | - |
| Air quality (PSI) | 101 to 200 | Above 200 |

Gemini does two jobs: it turns a typed plan into an activity, area and time, and it explains the verdict. It never decides the verdict or looks up the weather.

## Setup Instructions

1. Clone the repository and go into it:
   ```
   git clone https://github.com/apoorjuicer/aicourse-outdoor-advisor.git
   cd aicourse-outdoor-advisor
   ```
2. Create a virtual environment:
   ```
   python -m venv venv
   ```
   If Windows says Python was not found, use `py -m venv venv` instead.
3. Activate it:
   - Windows PowerShell: `.\venv\Scripts\Activate.ps1`
   - Windows Command Prompt: `venv\Scripts\activate.bat`
   - macOS or Linux: `source venv/bin/activate`
4. Install the libraries:
   ```
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to a new file called `.env`:
   - Windows: `copy .env.example .env`
   - macOS or Linux: `cp .env.example .env`
6. Get a free Gemini API key from https://aistudio.google.com/apikey and put it in `.env`:
   ```
   GOOGLE_API_KEY=your_key
   ```
7. Run the dashboard, which opens in your browser:
   ```
   streamlit run app.py
   ```
   To use the terminal version instead, run `python main.py`.

## Usage Examples

There are two ways to use the dashboard:

- **Type a plan**, such as `take my dog out at jurong lake gardens, 7pm`, and press **Check my plan**. Gemini fills in the controls and explains the verdict.
- **Choose it yourself** with the activity, location, date and time controls, or click an area on the map. The verdict, cards, map and charts update straight away.

**Example 1: a plan that clashes with the weather**

![The dashboard showing a "Don't go" verdict for a dog walk in Jurong East](dashboard.png)

This is a real run on 17 December 2026, after typing `take my dog out at jurong lake gardens tomorrow 2pm`:

- Gemini worked out that Jurong Lake Gardens is in Jurong East and that "tomorrow 2pm" is Friday 18 December, 2 PM.
- The app found thundery showers in the forecast and a 93% chance of rain, so the verdict is **Don't go**.
- It suggested 8 PM, the nearest time with no warnings.

**Example 2: a plan that works**

This is a real reply from the earlier terminal version, for the same walk on a dry evening:

```
Plan: i want to take my dog out at jurong lake gardens and 7pm

Verdict: Go
Reason: The forecast for the period "Thu 17 Dec 6 PM to Fri 18 Dec 6 AM" is "Cloudy".
Alternative: Bring extra water for your dog to stay hydrated during the walk.
```

## Known Limitations

- It can only look about 4 days ahead. Beyond roughly 24 hours it uses one official forecast for the whole day and all of Singapore, so that advice is less exact.
- Only the 2-hour forecast is specific to an area. For later times the app uses one of five regions, and the matching of areas to regions in `weather.py` is an approximation.
- The official forecast and the chance of rain come from two different services, so they sometimes disagree. The app uses whichever is worse.
- The PSI is the current reading, not a forecast. For later days the app shows it but doesn't count it in the verdict.
- It treats every activity as outdoors, and it doesn't check heat stress or lightning alerts.

## Future Improvements

- Use the phone's location, so you don't have to choose where you are.
- Add heat stress (WBGT) and lightning alerts.
