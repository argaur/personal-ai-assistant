# `context/` — your private profile

The job-application subsystem (`#apply`, `#jd`, `#hunt`) and the LinkedIn content
pipelines read a small set of Markdown files from this folder to ground everything
they generate in *your* real background and voice.

These files hold personal data, so the real versions are **git-ignored**. Only the
`*.example.md` templates are committed.

## Setup

Copy each template and fill it in with your own details:

```bash
cp context/profile.example.md            context/profile.md
cp context/style.example.md              context/style.md
cp context/job_hunt_strategy.example.md  context/job_hunt_strategy.md
# story_bank.md is created automatically by #jd as it extracts STAR stories
```

| File | Read by | Purpose |
|------|---------|---------|
| `profile.md` | `#apply`, `#jd` | Your career history, projects, and skills — the source of truth for fit scoring and document generation. |
| `style.md` | `#apply` | How your writing should sound (tone, vocabulary, phrases to avoid). |
| `job_hunt_strategy.md` | `#jd`, `#hunt` | What you're targeting: roles, archetypes, comp bar, deal-breakers. |
| `story_bank.md` | `#jd` (auto-appended) | A growing bank of STAR stories extracted from job descriptions you prep for. |

Nothing here ships to the public repo except the templates — keep it that way.
