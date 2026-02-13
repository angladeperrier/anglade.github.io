#!/usr/bin/env python3
from __future__ import annotations

import argparse

from centris_agent import CommercialProfitabilityAgent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Agent IA autonome pour analyser la rentabilité des logements commerciaux Centris."
    )
    parser.add_argument("--config", default="config.json", help="Chemin du fichier de configuration JSON")
    parser.add_argument(
        "--mode",
        choices=["once", "daemon"],
        default="once",
        help="once = une exécution, daemon = exécution continue",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    agent = CommercialProfitabilityAgent(args.config)

    if args.mode == "once":
        results = agent.run_once()
        print(f"Analyses complétées: {len(results)}")
        return

    agent.run_forever()


if __name__ == "__main__":
    main()
