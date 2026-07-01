# Notion — Setup

The assistant uses Notion as its structured store. You create an internal integration, share a
set of databases with it, and paste each database's **data-source id** into `.env`.

## 1. Create the integration

1. Go to [notion.so/my-integrations](https://www.notion.so/my-integrations) → **New integration**.
2. Copy the **Internal Integration Secret** → `.env` as `NOTION_API_KEY` (starts with `ntn_`).

## 2. Create the databases

Create these databases (a simple table each is fine — the code creates pages with the properties
it needs). Then **share each one with your integration** (database → `•••` → *Connections* → add
your integration).

| Env var | Database | Used by |
|---------|----------|---------|
| `NOTION_DB_ID` | Post Ideas | `#idea`, `#mine`, `#post` |
| `NOTION_POSTS_DB_ID` | LinkedIn Posts | `#post`, `#done` |
| `NOTION_LINKS_DB_ID` | Saved Links | URL logging, `#links` |
| `NOTION_CAPTURES_DB_ID` | Captures | `#capture`, `#note`, `#journal` |
| `NOTION_RSS_SOURCES_DB_ID` | RSS Sources | `#rss` |
| `NOTION_RSS_SUGGESTIONS_DB_ID` | RSS Suggestions | RSS pipeline |
| `NOTION_TASKS_DB_ID` | Tasks | `#task` |

**Optional** (features degrade gracefully if unset):

| Env var | Database | Used by |
|---------|----------|---------|
| `NOTION_APPLICATIONS_DB_ID` | Applications | `#apply`, `#followup` |
| `NOTION_FOOD_DB_ID` | Food Places | `#food` |
| `NOTION_JOB_COMPANIES_DB_ID` | Job Companies | `#hunt` |

## 3. Get each data-source id

Open a database as a full page. The URL looks like:

```
https://www.notion.so/<workspace>/<32-char-hex>?v=<view-id>
```

The 32-character hex before `?v=` is the id. Paste it into the matching env var. (The code uses
the Notion API's data-source model — if you use the newer multi-source databases, use the
**data source** id.)

## 4. Verify

With the integration shared and ids set, `#idea test` should create a page in your Post Ideas
database. If it 404s, the database almost certainly isn't shared with the integration yet.
