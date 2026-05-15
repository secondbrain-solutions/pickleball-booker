# Pickleball Booker

Chat-style booking assistant for Willis Park pickleball courts. Type plain English ("Tuesday morning", "Friday 8am court 3") and get court availability with one-tap booking links.

**Live:** https://pickleball-booker.onrender.com

## What it does

- Parses natural-language requests for date, time, and court
- Scrapes live availability from the venue's public booking endpoint
- When you give a specific time and court, redirects straight to the booking page if free
- Falls back to showing nearby alternatives when the requested slot isn't available
- Generates per-profile bookmarklets that auto-fill the venue's booking form (name, phone, email) and click Next — so booking is one tap on the venue page instead of typing details every time

## Tech

- Python 3, FastAPI, httpx, BeautifulSoup, cachetools
- Pure-Python intent parsing (no AI dependency)
- Vanilla HTML/CSS/JS frontend, localStorage for profile storage
- Deployed on Render free tier; UptimeRobot keeps it warm

## Local development

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8080
# Visit http://localhost:8080
```

Run tests:
```bash
python -m pytest
```

## Project layout

```
app/
  main.py        # FastAPI routes (/chat, /health)
  intent.py      # Natural language → structured intent
  scraper.py     # Venue API client + HTML parser
  formatter.py   # Slot list → markdown chat message
static/
  index.html     # Chat UI + profile/bookmarklet panel
tests/           # pytest suite
docs/plans/      # Design docs
render.yaml      # Render deployment config
```
