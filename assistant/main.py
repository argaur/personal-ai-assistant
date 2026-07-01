"""
LinkedIn Post Automation — Personal Telegram Assistant
Usage:
  python main.py --mode listen           Start the Telegram bot (always-on listener)
  python main.py --mode post             Generate a post from a random blank idea and send to Telegram
  python main.py --mode newsletter       Read Gmail newsletters and write to Obsidian vault
  python main.py --mode mine             Scan Obsidian vault for modified notes → Notion Post Ideas
  python main.py --mode brief            Compose and send the morning brief to Telegram
  python main.py --mode rss              Fetch RSS/Reddit/Twitter feeds and send digest
  python main.py --mode digest           Send content digest — newsletters + RSS in one message
  python main.py --mode auth-check       Probe GWS token health and alert via Telegram if expired
  python main.py --mode memory-digest    Synthesize daily memory digest → Obsidian AI Memory/
"""
import argparse
import sys
import config


def run_listen() -> None:
    from bot.listener import start
    start()


def run_post() -> None:
    from pipelines import post_writer
    from integrations import notion, telegram

    idea = notion.get_random_blank_idea()
    if idea is None:
        telegram.send_message("No blank ideas available in Notion. Add some with #idea.")
        print("No blank ideas found.")
        return

    print(f"Generating post for: {idea['Context_Entity']}")
    post = post_writer.generate(idea)

    telegram.send_message(post)
    notion.mark_scheduled(idea["page_id"])
    notion.save_post(idea, post)
    print("Post sent to Telegram, idea marked as Scheduled, saved to Posts DB.")


def run_newsletter() -> None:
    from pipelines import newsletter_to_obsidian
    newsletter_to_obsidian.run()


def run_mine() -> None:
    import obsidian_idea_miner
    obsidian_idea_miner.mine()


def run_brief() -> None:
    from pipelines import morning_brief
    morning_brief.run()


def run_rss() -> None:
    from pipelines import rss_feed
    rss_feed.run()


def run_digest() -> None:
    from pipelines import content_digest
    content_digest.run()


def run_memory_digest() -> None:
    from pipelines.memory_digest import run
    run()


def main() -> None:
    parser = argparse.ArgumentParser(description="LinkedIn Post Automation Bot")
    parser.add_argument(
        "--mode",
        choices=["listen", "post", "newsletter", "mine", "brief", "rss", "digest", "auth-check", "food-scan", "memory-digest"],
        required=True,
        help=(
            "listen: start bot listener | "
            "post: generate and send a LinkedIn post | "
            "newsletter: read Gmail and write to Obsidian | "
            "brief: send morning brief to Telegram | "
            "rss: fetch RSS/Reddit/Twitter feeds and send digest | "
            "digest: send content digest — newsletters + RSS in one message | "
            "auth-check: probe GWS token and alert if expired"
        ),
    )
    args = parser.parse_args()
    config.validate()

    if args.mode == "listen":
        run_listen()
    elif args.mode == "post":
        run_post()
    elif args.mode == "newsletter":
        run_newsletter()
    elif args.mode == "mine":
        run_mine()
    elif args.mode == "brief":
        run_brief()
    elif args.mode == "rss":
        run_rss()
    elif args.mode == "digest":
        run_digest()
    elif args.mode == "auth-check":
        from pipelines.auth_check import run
        run()
    elif args.mode == "food-scan":
        from pipelines.reddit_food_scan import run
        run()
    elif args.mode == "memory-digest":
        run_memory_digest()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
