import argparse
import json
import logging
import sys
from pathlib import Path

from pydantic import ValidationError

from .graph import check
from .models import CheckError, Request
from .provider import OpenRouter


def read(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit * 4 + 1)
    if len(data) > limit * 4:
        raise CheckError("File exceeds size limit.")
    return data.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(
        description="Check an answer against a policy (offline by default)."
    )
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--reference", metavar="FILE")
    parser.add_argument("--answer", metavar="FILE")
    parser.add_argument("--question", help="Customer question for display only")
    parser.add_argument(
        "--required", metavar="FILE", help="One required policy line per row"
    )
    parser.add_argument("--live", action="store_true", help="Send text to OpenRouter")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    if args.verbose:
        logging.getLogger("grounded").setLevel(logging.INFO)
    if args.demo:
        if (
            args.live
            or args.reference
            or args.answer
            or args.required
            or args.question is not None
        ):
            parser.error("--demo runs alone and offline")
        reference = read("data/policies/returns.txt", 20000)
        cases = json.loads(read("data/examples/cases.json", 10000))
        reports = {
            c["name"]: check(
                Request(
                    reference=reference,
                    answer=c["answer"],
                    required=c.get("required", []),
                )
            ).model_dump()
            for c in cases
        }
        print(json.dumps(reports, indent=2))
        return
    if not args.reference or not args.answer:
        parser.error("Supply --reference and --answer or use --demo")
    if args.question is not None and (
        not args.question.strip() or len(args.question) > 2000
    ):
        parser.error("Question must contain 1 to 2000 characters")
    req = Request(
        reference=read(args.reference, 20000),
        answer=read(args.answer, 4000),
        required=read(args.required, 10020).splitlines() if args.required else [],
    )
    result = check(req, OpenRouter.configured()) if args.live else check(req)
    if args.question is None:
        print(result.model_dump_json(indent=2))
    else:
        print(
            json.dumps(
                {
                    "question": args.question.strip(),
                    "answer": req.answer.strip(),
                    "groundedness_percent": round(result.groundedness * 100, 2),
                    **result.model_dump(),
                },
                indent=2,
            )
        )


def run():
    try:
        main()
        return 0
    except ValidationError as e:
        for err in e.errors(include_input=False, include_context=False):
            print("Invalid", *err["loc"], err["msg"], file=sys.stderr)
        return 2
    except (OSError, UnicodeError):
        print("Cannot read input. Check paths and UTF-8 encoding.", file=sys.stderr)
        return 2
    except CheckError as e:
        print(str(e), file=sys.stderr)
    except Exception:
        print("Unexpected error. No score issued.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(run())
