# System Overview

How a message flows from Telegram through the router to handlers, pipelines, LLM calls, and
external services.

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

    HERM[hermes/<br/>parallel Nous agent<br/>custom #think skill]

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
    U -.->|second surface| HERM
```
