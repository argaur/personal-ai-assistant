# Hermes — Setup

[Hermes](https://github.com/NousResearch/hermes) is an open-source personal AI agent by
[Nous Research](https://nousresearch.com/). This repo runs it as a **second, parallel agent**
next to the Telegram `assistant` — same VM, different surface — to compare an agentic runtime
against the hand-built router-and-handler bot.

**This repo does not vendor Hermes.** Install it upstream, then drop in the customizations
from [`hermes/`](../../hermes/).

## 1. Install Hermes (upstream)

Follow the official instructions at <https://github.com/NousResearch/hermes>. That gives you a
`~/.hermes/` directory with the stock skills, `SOUL.md`, and the `hermes` CLI.

## 2. Add the custom `#think` skill

```bash
cp hermes/skills/think.md ~/.hermes/skills/think.md
```

`think.md` is the only skill here that isn't part of stock Hermes — everything else in
`~/.hermes/skills/` ships upstream. It produces a fixed PROBLEM → OPTIONS → RECOMMENDATION →
WATCH-OUT-FOR structure and appends a one-line decision log to memory after each call. It's the
first handler I ported from the Telegram bot's `#think` into the Hermes skill format.

## 3. Seed long-term memory

```bash
cp hermes/memories/MEMORY.example.md ~/.hermes/memories/MEMORY.md
# then edit ~/.hermes/memories/MEMORY.md with your real profile
```

Hermes reads `~/.hermes/memories/MEMORY.md` as persistent context across sessions.

## 4. Config

```bash
cp hermes/config.example.yaml ~/.hermes/config.yaml
```

Sets the default model (Sonnet 4.6 here). Adjust to taste.

## 5. Run it as a daemon

On the VM, install the systemd unit so the gateway survives reboots:

```bash
sudo cp hermes/deploy/hermes-bot.service /etc/systemd/system/hermes-bot.service
sudo systemctl daemon-reload
sudo systemctl enable --now hermes-bot.service
sudo systemctl status hermes-bot.service
```

The unit runs `hermes gateway` as the `ubuntu` user with `Restart=always`. It runs independently
of the Telegram `assistant`'s own service — the two agents don't share a process.

## Why run both?

The Telegram `assistant` is a deterministic keyword router: fast, predictable, cheap. Hermes is
a general agentic runtime. Running them side by side is a deliberate experiment in *where an
agent framework beats hand-written handlers and where it doesn't* — the kind of build-vs-adopt
question a PM should have a real answer to, not a slide about.
