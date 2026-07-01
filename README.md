# personal-ai-assistant

**A personal AI operating system I designed, built, and run in production.** One Telegram bot,
28 commands, five daily automations, a custom Google Workspace CLI, and a parallel agent
runtime — all on a single $5 VM. This repo is the sanitized, runnable template of the system I
use every day.

> Built by a product manager who ships. The interesting part isn't that it works — it's the
> product decisions underneath: what to route where, which model to spend on, where to keep a
> human in the loop, and what to *not* build.

---

## What it is

A message-driven assistant that turns a Telegram chat into the front-end for my entire personal
operating stack:

- **Content pipeline** — capture ideas, refine them, and generate LinkedIn posts in my own voice.
- **Job-application subsystem** — score a job description for fit, then generate the email /
  cover letter / résumé bullets, with salary-negotiation prep.
- **Second brain** — quick-capture to Obsidian + Notion, daily notes, journaling, career log.
- **Research** — Gmail newsletter digests, link summarization, RSS/Reddit ingestion, web-grounded Q&A.
- **Productivity** — tasks triple-written to Notion + Obsidian + Google Tasks, reminders, calendar, Drive search.

It's three components in one repo:

| Component | What it is |
|-----------|-----------|
| [`assistant/`](assistant/) | The Telegram bot — router, 28 handlers, multi-step LLM pipelines, service integrations, a SQLite "Memory OS". |
| [`gws-cli/`](gws-cli/) | A custom Google Workspace CLI (Gmail, Calendar, Tasks, Drive, Contacts) behind **one** OAuth flow. The bot shells out to it. |
| [`hermes/`](hermes/) | My customizations on top of the open-source [Hermes agent](https://github.com/NousResearch/hermes) — run as a second, parallel agent to compare an agentic runtime against a hand-built router. |

---

## Architecture

```mermaid
flowchart TB
    U([You on Telegram])

    subgraph assistant["assistant — Telegram bot"]
        L[listener.py<br/>long-poll]
        R{router.py<br/>keyword match}
        H[28 handlers<br/>bot/handlers/*]
        F[freetext.py<br/>NL catch-all]
        P[pipelines/<br/>multi-step LLM flows]
        I[integrations/<br/>service adapters]
        S[(state.py<br/>SQLite<br/>Memory OS)]
    end

    subgraph llm["LLM layer — Anthropic"]
        HK[Claude Haiku 4.5<br/>routing · extraction · scoring]
        SN[Claude Sonnet 4.6<br/>heavy generation]
    end

    subgraph ext["External services"]
        N[(Notion<br/>7 databases)]
        OB[(Obsidian vault<br/>via rclone)]
        GWS[gws-cli<br/>Gmail · Calendar · Tasks · Drive · Contacts]
        TAV[Tavily web search]
        GH[GitHub API]
    end

    U -->|#command / text / URL| L --> R
    R -->|matched trigger| H
    R -->|no match| F
    H --> P
    H --> I
    P --> I
    P -.->|cheap calls| HK
    P -.->|document gen| SN
    F -.-> HK
    F --> TAV
    I --> N
    I --> OB
    I --> GWS
    I --> GH
    H --> S
    P --> S
```

A message hits `listener.py`, `router.py` matches the leading keyword against a registry of
handlers (adding a flow = one import + one list entry), and anything unmatched falls through to
a Claude-powered natural-language catch-all. Handlers call **pipelines** (multi-step LLM flows)
and **integrations** (service adapters), and persist to a SQLite "Memory OS."

Deeper write-up and decision records: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

---

## LLM orchestration

The system is **model-tiered on purpose**. Haiku does the high-volume work; Sonnet is reserved
for the one artifact whose quality changes an outcome.

```mermaid
flowchart LR
    IN([message]) --> H{high-volume?}
    H -->|routing · extraction · classification · fit scoring| HK[Claude Haiku 4.5]
    H -->|application document · post writer| SN[Claude Sonnet 4.6]
    HK --> GATE{"#apply: GO?"}
    GATE -->|you approve| SN
```

The `#apply` flow is a **two-call pipeline**: `score_fit` runs on Haiku and returns a JSON fit
score with strengths/gaps; only if you choose to proceed does `generate_doc` spend a Sonnet call.
It's a cost control *and* a human-in-the-loop decision checkpoint. Full diagram:
[docs/diagrams/llm-orchestration.md](docs/diagrams/llm-orchestration.md).

---

## Command catalog

<details>
<summary><b>28 commands across 7 groups</b> (click to expand)</summary>

**✍️ Content**
- `#idea <text> [url]` — save a post idea → Notion
- `#post [keyword]` — generate a LinkedIn post (type picker)
- `#done` — mark latest draft published · `#skip` — discard scheduled idea
- `#mine` — mine newsletters + Obsidian → Notion ideas

**📥 Capture**
- `#capture <text> [#tags]` — life log → Obsidian + Notion
- `#note` — today's daily note · `#journal` — dated entry · `#career` — career log
- `#think <question>` — structured Problem / Options / Recommendation + memory injection

**💼 Job hunt**
- `#hunt` — weekly strategy + priorities
- `#apply <JD>` — fit score → document generator (email / CV / salary)
- `#jd <JD or file>` — full interview prep + GO/NO-GO (accepts .txt/.pdf/.docx uploads)
- `#followup` — applications pending follow-up > 3 days

**🔍 Research**
- `#scan` — Gmail newsletters → scored digest
- `https://…` `[#tags]` — summarize + save link (YouTube enriched)
- `#links [N] [#tag]` — browse saved links · `#rss add/list` — manage feeds

**📅 Productivity**
- `#task <project> <desc>` — triple-write: Notion + Obsidian + Google Tasks
- `#remind <task> [at <time>]` — natural language → Google Tasks
- `#cal [week]` — Calendar + Contacts enrichment · `#drive <query>`

**🔎 Search & food**
- `#search <query>` — cross-DB intent detection + drill-down
- `#food [city] [type]` — random picks from a places DB

**⚙️ System**
- `#status` · `#gh` (GitHub) · `#reauth` (Google Workspace re-auth) · plain text → Haiku + Tavily

</details>

---

## Tech stack

- **Language:** Python 3.13
- **LLM:** Anthropic Claude (Haiku 4.5 + Sonnet 4.6), tiered by task
- **Bot:** `python-telegram-bot`
- **Data:** Notion (7 databases) · Obsidian (Markdown, Google-Drive-synced) · SQLite (local state)
- **Google Workspace:** custom CLI over the Google API Python client, one OAuth flow, 5 read-only scopes
- **Web grounding:** Tavily
- **Runtime:** Oracle Cloud free-tier VM (Ubuntu 22.04), systemd daemons, GitHub Actions CI/CD
- **Second agent:** [Hermes](https://github.com/NousResearch/hermes) (Nous Research)

---

## Repository layout

```
personal-ai-assistant/
├── assistant/            # Telegram bot
│   ├── bot/              #   listener · router · 28 handlers
│   ├── pipelines/        #   multi-step LLM flows
│   ├── integrations/     #   Notion · Obsidian · GWS · Tavily · GitHub · state (Memory OS)
│   ├── prompts/          #   prompt engineering (post writer, apply, jd, think, idea refiner)
│   ├── context/          #   your private profile (templates only are committed)
│   └── tests/            #   pytest suite
├── gws-cli/              # Google Workspace CLI + credentials.example.json
├── hermes/               # Hermes customizations (custom #think skill, memory, systemd)
├── docs/
│   ├── diagrams/         # Mermaid sources
│   └── setup/            # Telegram · Notion · Google Workspace · Hermes setup guides
├── .env.example
└── ARCHITECTURE.md
```

---

## Setup

Full guides live in [`docs/setup/`](docs/setup/). The short version:

```bash
git clone <this-repo> personal-ai-assistant && cd personal-ai-assistant
cp .env.example .env                      # fill in tokens & Notion DB ids

# assistant
cd assistant
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp context/profile.example.md context/profile.md    # fill in your profile
python main.py

# gws-cli (separate OAuth setup)
cd ../gws-cli && pip install -r requirements.txt
cp credentials.example.json credentials.json        # from GCP; see docs/setup
python cli.py cal today                             # first run does OAuth
```

| Guide | Covers |
|-------|--------|
| [telegram-setup.md](docs/setup/telegram-setup.md) | Create the bot, get your token & chat id |
| [notion-setup.md](docs/setup/notion-setup.md) | The 7 databases and their env vars |
| [google-workspace-setup.md](docs/setup/google-workspace-setup.md) | GCP OAuth app, scopes, and the **Testing→Production 7-day-token gotcha** |
| [hermes-setup.md](docs/setup/hermes-setup.md) | Install Hermes upstream, drop in customizations |

---

## Design decisions worth reading

A few choices that show the product thinking, expanded in [ARCHITECTURE.md](ARCHITECTURE.md):

- **Keyword router over an agent framework** for the primary bot — deterministic, debuggable,
  and cheap. The agentic approach runs *in parallel* as Hermes so the tradeoff is measured, not assumed.
- **Tiered models** — Haiku for volume, Sonnet only for the one artifact that changes an outcome.
- **Human-in-the-loop by default** on anything that spends a premium call or leaves a paper trail.
- **Triple-write productivity** — one `#task` lands in Notion, Obsidian, and Google Tasks, because
  each surface has a different reason to exist.

---

## License

[MIT](LICENSE) © 2026 Gaurav Gupta
