import argparse
import json
from pathlib import Path

from .service import collect_and_publish
from .storage import DEFAULT_OUTPUT, search_published


def main() -> None:
    parser = argparse.ArgumentParser(prog="web-agent", description="Collect and search practice-site quotes")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="directory for published data")
    commands = parser.add_subparsers(dest="command", required=True)
    scrape = commands.add_parser("scrape", help="collect pages, validate, and save JSON and CSV")
    scrape.add_argument("--max-pages", type=int, default=2)
    search = commands.add_parser("search", help="search the last published data")
    filters = search.add_mutually_exclusive_group(required=True)
    filters.add_argument("--author")
    filters.add_argument("--tag")
    commands.add_parser("serve", help="start the MCP server over stdio")
    args = parser.parse_args()

    try:
        if args.command == "scrape":
            result = collect_and_publish(args.max_pages, args.output)
            print(json.dumps(result, indent=2))
            if result["status"] == "HOLD":
                parser.exit(2)
        elif args.command == "search":
            print(json.dumps(search_published(args.output, args.author, args.tag), indent=2))
        else:
            from .server import create_server

            create_server(args.output).run(transport="stdio")
    except (ValueError, OSError) as error:
        parser.exit(1, f"web-agent: {error}\n")


if __name__ == "__main__":
    main()
