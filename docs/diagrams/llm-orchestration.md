# LLM Orchestration

The bot is deliberately **model-tiered**: cheap, fast **Haiku** does the high-volume work
(intent routing, extraction, classification, fit scoring), and **Sonnet** is reserved for the
one thing that actually needs a stronger model — writing a polished application document. The
`#apply` flow is the clearest example: a two-call pipeline that scores on Haiku, then generates
on Sonnet only if you proceed.

```mermaid
flowchart TB
    IN([Incoming message])

    IN --> RT{Trigger?}
    RT -->|"#command"| CMD[Handler]
    RT -->|"plain text"| FT["freetext.py<br/>Haiku: intent + Tavily grounding"]

    CMD --> D{Which pipeline?}

    subgraph haiku["Claude Haiku 4.5 — cheap / high-volume"]
        EX["Extraction<br/>#idea · #mine · #scan · #link"]
        CL["Classification<br/>idea_refiner: Learning/Building/Engagement/Humor"]
        SC["Fit scoring<br/>apply: score_fit → JSON"]
        SAL["Salary script<br/>apply: generate_salary_script"]
    end

    subgraph sonnet["Claude Sonnet 4.6 — reserved for hard generation"]
        GEN["Document generation<br/>apply: generate_doc (email / cover letter / bullets)"]
        POST["Post writer<br/>content-type-aware, anti-AI-voice"]
    end

    D --> EX
    D --> CL
    D --> POST

    %% #apply two-call pattern
    D -->|"#apply"| SC
    SC -->|"score + strengths/gaps<br/>you decide GO"| GATE{Proceed?}
    GATE -->|yes| GEN
    GATE -->|salary| SAL
    GEN --> OUT([Draft back to you])
    SAL --> OUT
    EX --> OUT
    CL --> OUT
    POST --> OUT
    FT --> OUT
```

**Why this shape**

- **Cost/latency:** the vast majority of calls are routing and extraction — Haiku handles them
  at a fraction of the cost and returns fast enough to feel synchronous over Telegram.
- **Quality where it counts:** an application email is the one artifact whose quality directly
  affects an outcome, so it gets Sonnet.
- **Human-in-the-loop gate:** `#apply` never burns a Sonnet call until you've seen the Haiku fit
  score and chosen to proceed — the two-call split is a cost control *and* a decision checkpoint.
