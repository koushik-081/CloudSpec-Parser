import argparse
import sys

from cloud_spec_parser.llm_client import LLMCallError, MissingAPIKeyError
from cloud_spec_parser.parser import parse_workload_request, stream_architecture_brief


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract structured cloud specs using the native Gemini SDK."
    )
    parser.add_argument("text", help="Messy cloud deployment request text.")
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Also stream a human-readable architecture readiness brief.",
    )
    args = parser.parse_args()

    try:
        result = parse_workload_request(args.text)
    except (MissingAPIKeyError, LLMCallError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(result.model_dump_json(indent=2))

    if args.stream:
        print("\n--- Architecture Readiness Brief ---")
        for chunk in stream_architecture_brief(result.spec):
            print(chunk, end="", flush=True)
        print()


if __name__ == "__main__":
    main()
