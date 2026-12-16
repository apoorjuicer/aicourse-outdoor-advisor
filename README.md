# Outdoor Plan Advisor

A command-line app that tells you whether your outdoor plan in Singapore is a good idea, using the live weather forecast and Google Gemini. It is for anyone in Singapore planning a run, a ride, a picnic or any other outdoor activity.

## Problem Statement

A weather app tells you the forecast, but you still have to find the right area and time, then decide what it means for your plan. This app lets you type the plan in your own words and gives you a verdict, the reason for it and an alternative. This is useful in Singapore, where showers can affect one area or time of day and not another.

## Technology Stack

- **Language:** Python 3.10 or later
- **AI:** Google Gemini API, through `google-genai`
- **Weather data:** data.gov.sg 2-hour and 24-hour forecasts (no key needed)
- **Other libraries:** `requests` to fetch the weather, `python-dotenv` to load the API key

| File | What it does |
|---|---|
| `main.py` | Runs the app: asks for a plan, runs each step and shows the reply |
| `advisor.py` | Holds the system prompts and makes the Gemini calls |
| `weather.py` | Fetches the forecasts and picks the one that matches the plan |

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
7. Run the app:
   ```
   python main.py
   ```

## Usage Examples

**A complete plan**

```
Your plan: Run at Clementi at 5pm

Verdict: Don't go
Reason: There are "Thundery Showers" in the forecast for "Thu 17 Dec 12 PM to Thu 17 Dec 6 PM".
Alternative: Consider the drier upcoming period from "Thu 17 Dec 6 PM to Fri 18 Dec 6 AM" which is forecast to be "Cloudy".
```

**A plan with details missing**

```
Your plan: Is it okay to go cycling later?

I still need to know where in Singapore and what time. Please type the whole plan again.
```

Type `quit` to close the app.

## Known Limitations

- It can only advise on roughly the next 24 hours, because that is as far as the forecasts it uses go.
- Only the 2-hour forecast is specific to an area. For later times the app uses one of five regions, and the matching of areas to regions in `weather.py` is an approximation.
- It does not remember earlier plans, so each plan must be typed in full.
- It looks at the rain forecast only, not at haze, heat or lightning alerts.

## Future Improvements

- Remember the conversation, so you can ask "what about 7pm?" as a follow-up.
- Add air quality (PSI) and temperature to the advice.
