from __future__ import annotations

import argparse
from pathlib import Path

from lrag.config.loader import load_config
from lrag.pipelines.offline import build_minimal_index
from lrag.pipelines.online import answer_question


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Minimal runnable LRAG CLI")
    parser.add_argument(
        "--config",
        default="configs/settings.demo.json",
        help="Path to a JSON config file.",
    )

    common_parser = argparse.ArgumentParser(add_help=False)
    common_parser.add_argument(
        "--config",
        default="configs/settings.demo.json",
        help="Path to a JSON config file.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    build_cmd = subparsers.add_parser(
        "build-index",
        help="Build keyword index from local documents.",
        parents=[common_parser],
    )
    build_cmd.add_argument(
        "--input-dir",
        help="Override raw_data_dir from config.",
    )

    ask_cmd = subparsers.add_parser(
        "ask",
        help="Ask a question against the built index.",
        parents=[common_parser],
    )
    ask_cmd.add_argument("--question", required=True, help="Question text.")
    ask_cmd.add_argument(
        "--no-rebuild",
        action="store_true",
        help="Fail if the index is missing instead of auto-building it.",
    )

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[3]
    config_path = getattr(args, "config", None) or "configs/settings.demo.json"
    config = load_config(config_path)

    if args.command == "build-index":
        if args.input_dir:
            config.paths.raw_data_dir = args.input_dir
        output_path = build_minimal_index(config, project_root)
        print(f"Index built: {output_path}")
        return 0

    if args.command == "ask":
        response = answer_question(
            question=args.question,
            config=config,
            project_root=project_root,
            rebuild_if_missing=not args.no_rebuild,
        )
        print(response)
        return 0

    parser.error("Unknown command.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
