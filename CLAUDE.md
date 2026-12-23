# PretzTube

A kid-safe YouTube viewer for our family (Flask + Jinja + plain CSS/JS), deployed on
DigitalOcean from `main`. `pretztube_context.md` is out of date (it describes an old
static site); trust the code and this file.

## Design rules

- The kids can't read. Navigation is symbols (🏠 home, 🌙 bedtime), not words.
- No search, and no playlists on the home page or admin panel (both removed on purpose).
- Videos play inline in their card. One plays at a time, and the screen stays awake.
- Cards: 4 across on desktop, 3 on landscape tablets (Kindle Fire), 2 portrait, 1 phone.
- Deep green background, cream cards, one gold accent (tokens in `static/style.css`).
  It shouldn't look AI-made.

## How data works

- `favorites.json` on the server is the live data. Admin changes only write that file.
- **Publish Changes** in `/admin` copies it to the `FAVORITES_DATA` env var on
  DigitalOcean. A redeploy likely wipes the file, so publish before pushing code.
- Watch history is only in the file (plus whatever was there at the last publish).
- There is no YouTube account login, and the API can't read real YouTube watch history.

## Running locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
set -a; source .env; set +a; .venv/bin/python3 app.py
```

- The checked-in `.env` has placeholders, so channel videos and banners won't load
  without a real `YOUTUBE_API_KEY`. Never commit a real key or password.
- If `.venv` is broken (new machine or Python upgrade), delete it and recreate it.
- When testing, don't play video out loud. Check the DOM or stub the iframe instead.

## Known issues

- The scrub bar doesn't work on the Fire tablet (skip buttons show instead). Probably
  YouTube's player; unconfirmed.
- Pause-other-videos and keep-screen-awake haven't been confirmed on a real Fire.
