# UptimeRobot Keep-Alive Design

**Date:** 2026-05-15
**Goal:** Prevent Render free-tier cold-start delay (~30s) by keeping the deployed service warm 24/7.

## Problem

Render's free tier spins the web service down after 15 minutes of inactivity. The first request after spin-down takes ~30 seconds to wake the container. Mum is an occasional user — she'll hit a cold start almost every time. Unacceptable UX.

## Solution

A free third-party monitoring service (UptimeRobot) pings the deployed URL at a fixed interval below the spin-down threshold. The service treats every ping as activity and never spins down.

## Why UptimeRobot

- Free tier: 50 monitors, 5-minute minimum check interval — we only need one monitor at 5 minutes
- Designed for exactly this pattern; no terms-of-service conflict on either side (Render does not forbid health-check pings; UptimeRobot's free tier markets this use case)
- HTTPS support, no auth required, simple email alerts
- No code or infrastructure changes on our side

## Prerequisites

- Render deployment is live and the public URL is known (e.g. `https://pickleball-booker.onrender.com`)
- An `/health` endpoint exists on the service that returns 200 OK with a small JSON payload — already present in `app/main.py` (returns `{"status": "ok"}`)

## Implementation Steps

### 1. Confirm the health endpoint is reachable
After deploying to Render:
```
curl https://<your-app>.onrender.com/health
```
Expected: `{"status":"ok"}` and HTTP 200. If this fails, fix that before proceeding.

### 2. Create UptimeRobot account
- Visit https://uptimerobot.com → Sign up (free tier)
- Verify email

### 3. Add the monitor
- Dashboard → **+ New monitor**
- **Monitor Type:** HTTPS
- **Friendly Name:** Pickleball Booker (or similar)
- **URL:** `https://<your-app>.onrender.com/health`
- **Monitoring Interval:** 5 minutes
- **Alert Contacts:** select your default email (auto-created on signup)
- Click **Create Monitor**

### 4. Verify it's working
- Wait ~10 minutes
- Dashboard should show the monitor as **Up** with a green status
- Render dashboard → Logs should show `GET /health 200` requests landing every 5 minutes
- Check Render's "Service" tab — service status should stay **Live** indefinitely instead of going to **Idle**

## Verification After 24 Hours

After a day, confirm:
- UptimeRobot dashboard shows 100% uptime (or close to it; some 1-2% blips on Render free tier are normal)
- Mum's first request of the day responds in <2 seconds (warm path) instead of ~30 seconds (cold start)

## What to Watch For

- **Render free-tier monthly hours:** Free tier allows 750 hours/month. Always-on uses ~720. We're inside the limit, but if you spin up other free Render services they'll share that budget.
- **Email alert noise:** If Render has an outage, UptimeRobot will email you on every flap. Acceptable for a low-stakes app; mute the alerts if it gets annoying.
- **False "Down" alerts during deploy:** Each Render deploy briefly returns 502 while the new container boots. UptimeRobot will flag this and send a "Down → Up" email pair. Ignore or mute during planned deploys.

## Rollback / Removal

If you ever want to stop the pinging:
- UptimeRobot dashboard → select monitor → **Pause** or **Delete**
- No changes required on Render's side; the service simply resumes its idle/spin-down behaviour

## Out of Scope

- Paid tiers / status pages / multi-region checks — not needed for one-user app
- Custom alert routing (SMS, Slack) — not needed; email is enough
- A self-hosted cron pinger (would require yet another always-on service — defeats the point)
