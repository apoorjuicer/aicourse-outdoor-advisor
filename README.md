# Outdoor Plan Advisor

A command-line app that tells you whether your outdoor plan in Singapore is a good idea, using the live weather forecast and Google Gemini. It is for anyone in Singapore planning a run, a ride, a picnic or any other outdoor activity.

## Problem Statement

A weather app tells you the forecast, but you still have to find the right area and time, then decide what it means for your plan. This app lets you type the plan in your own words and gives you a verdict, the reason for it and an alternative. This is useful in Singapore, where showers can affect one area or time of day and not another.

## Technology Stack

- **Language:** Python 3.10 or later
- **AI:** Google Gemini API, through `google-genai`
- **Weather data:** data.gov.sg 2-hour, 24-hour and 4-day forecasts, and air quality (PSI). No key needed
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

**A plan with a detail missing**

```
Your plan: i want to take my dog out at jurong lake gardens

I still need to know what time.
```

**A plan that clashes with the weather**

```
Your plan: i want to take my dog out at jurong lake gardens and 5pm

Checking: take my dog out, Jurong East, Thu 17 Dec 5 PM
Air quality now: PSI 27 (Good)
Verdict: Don't go
Reason: The forecast for the planned time ("Thu 17 Dec 12 PM to Thu 17 Dec 6 PM") is "Thundery Showers".
Alternative: Consider going during the drier period from Thu 17 Dec 6 PM to Fri 18 Dec 6 AM which is forecast to be Cloudy.
```

**The same plan at a better time**

```
Your plan: i want to take my dog out at jurong lake gardens and 7pm

Checking: take my dog out, Jurong East, Thu 17 Dec 7 PM
Air quality now: PSI 27 (Good)
Verdict: Go
Reason: The forecast for the period "Thu 17 Dec 6 PM to Fri 18 Dec 6 AM" is "Cloudy".
Alternative: Bring extra water for your dog to stay hydrated during the walk.
```

The app remembers your last plan, so you can also just type `7pm` or `what about 7pm?` instead of the whole plan again.

Type `help` to see what the app can do, or `quit` to close it.

## Known Limitations

- It can only look about 4 days ahead. Beyond roughly 24 hours it uses one forecast for the whole day and all of Singapore, so that advice is less exact.
- Only the 2-hour forecast is specific to an area. For later times the app uses one of five regions, and the matching of areas to regions in `weather.py` is an approximation.
- It doesn't ask how long you'll be out. It warns you if rain is due within 2 hours of your start time, so it may miss rain that comes later than that.
- It remembers only the last plan, and forgets it when the app closes.
- The PSI is the current reading, not a forecast, so it may change before a later plan.
- It does not check heat or lightning alerts.

## Future Improvements

- Add temperature to the advice.
- For plans too far ahead to forecast, show the usual weather for that month.
- Add a web page so it can be used without a terminal.
- Add a web page that uses your phone's location, so you don't have to type where you are.
