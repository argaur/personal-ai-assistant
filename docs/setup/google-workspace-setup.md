# Google Workspace CLI — Setup

`gws-cli` talks to five Google APIs (Gmail, Calendar, Tasks, Drive, Contacts) through a
**single OAuth flow**. All scopes are read-only. This guide gets you from zero to a working
`token.json`.

## 1. Create a Google Cloud project

1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (or pick an existing one).

## 2. Enable the five APIs

APIs & Services → **Library** → enable each of:

- Gmail API
- Google Calendar API
- Google Tasks API
- Google Drive API
- People API (Contacts)

## 3. Configure the OAuth consent screen

APIs & Services → **OAuth consent screen**:

- User type: **External** (unless you're on a Workspace org and want Internal).
- Fill in app name, support email, developer email.
- **Scopes:** you can leave the scope list empty here — the CLI requests them at runtime.
  The five read-only scopes are declared in [`gws/auth.py`](../../gws-cli/gws/auth.py).
- **Test users:** add the Google account you'll authorize with.

## 4. Create the OAuth client credentials

APIs & Services → **Credentials** → **Create credentials** → **OAuth client ID**:

- Application type: **Desktop app**.
- Download the JSON. Save it as `gws-cli/credentials.json`.
  (Compare against [`credentials.example.json`](../../gws-cli/credentials.example.json) —
  it should have an `"installed"` root key.)

`credentials.json` and `token.json` are git-ignored. Never commit them.

## 5. First-run authorization

```bash
cd gws-cli
pip install -r requirements.txt
python cli.py cal today
```

On first run the CLI has no `token.json`, so it starts a local OAuth server on port `8080`
and prints a URL. Open it, sign in with your **test user** account, grant the read-only
scopes, and the browser redirect writes `token.json`. Subsequent runs reuse and silently
refresh that token.

### Running on a headless server (e.g. the Oracle VM)

The bot runs `gws-cli` on a VM with no browser. Authorize over an SSH tunnel:

```bash
ssh -L 8080:localhost:8080 -i ~/path/to/ssh-key.key USER@YOUR_VM_HOST
# then on the VM:
cd ~/gws-cli && rm -f token.json && python3 cli.py cal today
```

Open the printed `localhost:8080` URL in your **local** browser — the tunnel forwards the
redirect back to the VM, which writes `token.json` there. (The bot exposes this same flow via
the `#reauth` command.)

## ⚠️ The Testing → Production 7-day-token gotcha

This is the single most important thing to know, and it will silently break your setup a week
in if you miss it:

> **While your OAuth consent screen is in "Testing" publishing status, Google expires every
> refresh token after 7 days.** Your `token.json` stops refreshing, and every `gws-cli` call
> starts failing with an `invalid_grant` error — roughly a week after you set it up, for no
> apparent reason.

**Fix:** OAuth consent screen → **Publishing status** → **Publish app** (move to *In
production*). Because all requested scopes are read-only and this is a personal, single-user
tool, Google does **not** require verification for this transition — you'll get a warning
banner, click through it, and refresh tokens stop expiring.

If you're already stuck: publish the app, then delete `token.json` and re-run the
authorization once to mint a non-expiring refresh token.
