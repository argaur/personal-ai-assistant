# Architecture

This document explains how `personal-ai-assistant` is put together and records the decisions
that shaped it. The [README](README.md) covers *what* it does; this covers *why it's built this
way*.

## Contents
- [Request lifecycle](#request-lifecycle)
- [The three components](#the-three-components)
- [Layered design inside the bot](#layered-design-inside-the-bot)
- [Memory OS](#memory-os)
- [Decision records](#decision-records)

---

## Request lifecycle

1. **Ingress.** `bot/listener.py` long-polls Telegram. A message can be text, a URL, or a
   document upload (matched by its caption).
2. **Routing.** `bot/router.py` lowercases the message and finds the first handler whose
   `trigger` prefixes it. Handlers are a plain registry list — adding a flow is one import and
   one list entry. `/help` is generated from the same registry so docs never drift from code.
3. **Fallthrough.** No trigger matches → `bot/handlers/freetext.py`, a Claude-Haiku
   natural-language catch-all with optional Tavily web grounding.
4. **Work.** A handler orchestrates **pipelines** (multi-step LLM flows) and **integrations**
   (service adapters), then replies. Every routed command is recorded to the Memory OS.

See [docs/diagrams/system-overview.md](docs/diagrams/system-overview.md).

---

## The three components

### `assistant/` — the Telegram bot
The daily driver. A deterministic keyword router in front of 28 handlers, backed by a set of
LLM pipelines and service integrations. This is the surface that has to be fast, predictable,
and cheap, because it runs on every message.

### `gws-cli/` — Google Workspace CLI
A standalone CLI wrapping five Google APIs (Gmail, Calendar, Tasks, Drive, Contacts) behind a
**single** OAuth flow with five read-only scopes ([`gws/auth.py`](gws-cli/gws/auth.py)). The bot
consumes it as a **subprocess** rather than importing Google client libraries directly. See
[ADR-3](#adr-3-google-workspace-as-a-subprocess-cli).

### `hermes/` — a parallel agent
Only my customizations on top of the open-source [Hermes](https://github.com/NousResearch/hermes)
agent: a custom `#think` skill, a memory template, and a systemd unit. It runs as a *second*
agent next to the bot so I can compare an agentic runtime against hand-written handlers on the
same tasks. See [ADR-1](#adr-1-keyword-router-over-an-agent-framework).

---

## Layered design inside the bot

```
bot/handlers/   →  thin: parse input, call a pipeline/integration, format the reply
pipelines/      →  multi-step LLM flows (extract → classify → generate), model selection lives here
integrations/   →  one adapter per external service; the only layer that talks to the outside
prompts/        →  prompt engineering, isolated from control flow
```

The rule: **handlers stay thin, integrations own all I/O, pipelines own the LLM logic, prompts
own the wording.** This is what makes the codebase navigable — and it's why a new command is a
small, obvious change rather than a refactor.

Prompt engineering is treated as a first-class concern in [`prompts/`](assistant/prompts/):
content-type-aware post generation, an anti-"AI-voice" forbidden-phrase list, JSON-only
extraction contracts, and a profile-grounded application writer.

---

## Memory OS

`integrations/state.py` is a small SQLite layer that tracks command usage, scheduling state, and
cross-session context. Structured, queryable records live here; long-form personal knowledge
lives in Notion (7 databases) and Obsidian (Markdown). The split is deliberate — see
[ADR-4](#adr-4-notion--obsidian--sqlite-instead-of-one-store).

---

## Decision records

### ADR-1: Keyword router over an agent framework
**Context.** The primary interface is a personal bot I use dozens of times a day. Latency, cost,
and predictability matter more than open-ended autonomy.

**Decision.** Build the main bot as a deterministic keyword router with explicit handlers.
Run an agent framework (Hermes) *in parallel* rather than as the core.

**Why.** A router is debuggable, cheap, and never surprises me — when `#task` misbehaves I can
read exactly one handler. An agent loop trades that away for flexibility I mostly don't need on
known commands. Keeping Hermes alongside means the build-vs-adopt question is answered with lived
evidence, not a hunch: I can see, per task, where the agent actually wins.

**Tradeoff.** New *kinds* of requests need a new handler; the router can't improvise. That's an
acceptable cost for an interface whose value is being reliable.

### ADR-2: Tiered models + the two-call `#apply`
**Context.** LLM calls dominate both cost and latency. Most calls are routing, extraction, and
classification; a few are high-stakes generation.

**Decision.** Default to **Haiku 4.5**. Reserve **Sonnet 4.6** for genuine generation (the
application document, the post writer). Split `#apply` into two calls: `score_fit` (Haiku) →
you decide → `generate_doc` (Sonnet).

**Why.** The vast majority of traffic doesn't need a frontier model, and Haiku returns fast
enough to feel synchronous over chat. The one artifact whose quality changes an outcome — a job
application — gets the stronger model, and only *after* a cheap Haiku fit-score and my explicit
GO. The two-call split is simultaneously a cost control and a human-in-the-loop gate.

**Tradeoff.** Two calls add a round-trip and a branch. Worth it: I never spend a Sonnet call on a
role I wasn't going to pursue.

### ADR-3: Google Workspace as a subprocess CLI
**Context.** The bot needs Gmail/Calendar/Tasks/Drive/Contacts, but the bot runtime and the
Google auth lifecycle have very different shapes (the bot is a long-running daemon; OAuth needs an
interactive browser step and periodic re-auth).

**Decision.** Isolate all Google access in a separate `gws-cli` with its own single OAuth flow,
and have the bot shell out to it (`GWS_CLI_PATH`, `GWS_PYTHON`).

**Why.** One consent screen and one `token.json` cover five APIs. The CLI is independently
testable and usable on its own. Re-auth (including the headless-VM SSH-tunnel flow) is a
self-contained procedure the bot can surface via `#reauth` without carrying Google client
libraries in its own process. See [google-workspace-setup.md](docs/setup/google-workspace-setup.md)
for the OAuth setup and the Testing→Production 7-day-token gotcha.

**Tradeoff.** A subprocess boundary means serializing across a process line instead of a function
call. In exchange, auth complexity stays fully contained.

### ADR-4: Notion + Obsidian + SQLite instead of one store
**Context.** The system holds three different kinds of state: structured operational data,
long-form personal knowledge, and machine-local bookkeeping.

**Decision.** Use each store for what it's best at. **Notion** (7 databases) for structured,
queryable records I also browse in a UI. **Obsidian** (Markdown, Google-Drive-synced) for
long-form notes, journals, and captures I want as durable plain text. **SQLite** for local,
high-frequency bot state.

**Why.** Forcing all three into one store would compromise all three. `#task` triple-writes to
Notion, Obsidian, and Google Tasks precisely because each surface has a distinct reason to exist
(a queryable record, a permanent note, an actionable reminder).

**Tradeoff.** Multiple stores mean multiple integrations to maintain. The `integrations/` layer
absorbs that so the rest of the code never sees it.
