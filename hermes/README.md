# hermes/ — customizations only

This folder contains **only my customizations** on top of the open-source
[Hermes agent by Nous Research](https://github.com/NousResearch/hermes). It is **not** a fork
or a copy of Hermes — it holds just the files I authored to run Hermes as a second, parallel
personal agent alongside the Telegram `assistant`.

| Path | What it is |
|------|-----------|
| `skills/think.md` | Custom `#think` skill — structured problem → options → recommendation output. The first handler I ported from the Telegram bot into Hermes. |
| `memories/MEMORY.example.md` | Template for Hermes's long-term memory file (the real one holds personal data). |
| `config.example.yaml` | Runtime config (model selection). |
| `deploy/hermes-bot.service` | systemd unit that runs the Hermes gateway as a daemon on the VM. |

See [`docs/setup/hermes-setup.md`](../docs/setup/hermes-setup.md) for how these drop into a
real Hermes install.
