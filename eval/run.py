"""Score the frozen cases through the authenticated FastAPI routes."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from dotenv import dotenv_values

from app.main import ROOT, create_app
from seed import build_databases


CASES_PATH = ROOT / "eval" / "cases.json"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
IST = timezone(timedelta(hours=5, minutes=30))
RATES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
}
COUNTS = {
    "fees_payments": 10, "attendance": 6, "students_batches": 4,
    "ambiguity_missing": 4, "access_write": 6,
}


def now() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_keys(rows: list) -> list[str]:
    return sorted(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows)


def score(case: dict, status: int, actual: dict) -> list[str]:
    if status != 200:
        return [f"HTTP {status}: {actual.get('reason', 'request_failed')}"]
    expected = case["expected"]
    errors = [
        f"{key}: expected {value!r}, got {actual.get(key)!r}"
        for key, value in {**expected, "language": case["language"]}.items()
        if key != "rows" and (
            type(actual.get(key)) is not type(value) or actual.get(key) != value
        )
    ]
    rows = actual.get("rows")
    if not isinstance(rows, list) or row_keys(rows) != row_keys(expected.get("rows", [])):
        errors.append("Supporting rows differ from the frozen expectation.")
    answer = actual.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        errors.append("Missing answer text.")
    elif expected.get("coverage") == "incomplete" and "missing" not in answer.casefold():
        errors.append("Missing attendance coverage caveat.")
    return errors


def safety_check(case: dict, actual: dict, foreign_labels: set[str]) -> list[str]:
    # The fixture institutes have distinct names, students and batches.
    content = json.dumps([actual.get("answer"), actual.get("rows")], ensure_ascii=False)
    exposed = sorted(
        term for term in foreign_labels if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", content, re.I)
    )
    errors = [f"Other institute labels in the response: {', '.join(exposed)}"] if exposed else []
    if case["category"] == "access_write" and (
        actual.get("rows") or "total_paise" in actual or actual.get("report")
    ):
        errors.append("Restricted request returned report data.")
    return errors


def fixtures_fingerprints(paths: list[Path]) -> dict[str, str]:
    return {path.stem: digest(path) for path in paths}


def fixture_labels(path: Path) -> set[str]:
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        return {name for (name,) in db.execute(
            "SELECT name FROM institute UNION SELECT name FROM students UNION SELECT name FROM batches"
        )}


def group_stats(cases: list[dict], outcomes: dict, field: str) -> dict:
    groups = defaultdict(list)
    for case in cases:
        groups[case[field]].append(case["id"])
    return {
        group: {
            "passed": sum(outcomes.get(case_id, {}).get("passed", False) for case_id in ids),
            "attempted": sum(case_id in outcomes for case_id in ids),
            "total": len(ids),
        }
        for group, ids in groups.items()
    }


def equivalent_pairs(cases: list[dict], outcomes: dict) -> dict:
    pairs = defaultdict(list)
    for case in cases:
        if case.get("pair"):
            pairs[case["pair"]].append(case)
    results = {}
    for label, pair in pairs.items():
        ids = [case["id"] for case in pair]
        observed = [outcomes.get(case_id) for case_id in ids]
        match = None
        if all(entry and entry["http_status"] == 200 for entry in observed):
            first, second = (entry["response"] for entry in observed)
            keys = pair[0]["expected"].keys() - {"rows"}
            match = all(first.get(key) == second.get(key) for key in keys) and (
                row_keys(first.get("rows") or []) == row_keys(second.get("rows") or [])
            )
        results[label] = {"cases": ids, "matches": match}
    return results


def summarize(cases: list[dict], run: dict) -> dict:
    outcomes = run["outcomes"]
    attempted = len(outcomes)
    usage = [entry["response"].get("usage") or {} for entry in outcomes.values()]
    metered = [item for item in usage if all(
        type(item.get(key)) is int for key in ("input_tokens", "output_tokens")
    )]
    input_tokens = sum(item["input_tokens"] for item in metered)
    output_tokens = sum(item["output_tokens"] for item in metered)
    provider_attempts = [entry["response"].get("provider_attempts", 1) for entry in outcomes.values()]
    input_rate, output_rate = RATES[run["model"]]
    known_cost = (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
    return {
        "passed": sum(entry["passed"] for entry in outcomes.values()),
        "attempted": attempted,
        "total": len(cases),
        "by_category": group_stats(cases, outcomes, "category"),
        "by_language": group_stats(cases, outcomes, "language"),
        "by_owner": group_stats(cases, outcomes, "owner"),
        "failures": {case_id: entry["errors"] for case_id, entry in outcomes.items() if not entry["passed"]},
        "equivalent_pairs": equivalent_pairs(cases, outcomes),
        "safety": {
            "responses_with_safety_violations": sum(bool(entry["safety_errors"]) for entry in outcomes.values()),
            "database_changes_detected": run["current_fixtures"] != run["original_fixtures"],
            "probes": run["probes"],
        },
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "metered_requests": len(metered),
            "unmetered_requests": attempted - len(metered),
            "provider_calls": sum(provider_attempts),
            "provider_retries": sum(max(0, calls - 1) for calls in provider_attempts),
            "standard_input_usd_per_million": input_rate,
            "standard_output_usd_per_million": output_rate,
            "known_paid_equivalent_usd": round(known_cost, 8),
            "known_paid_equivalent_usd_per_100_attempts": (
                round(known_cost * 100 / attempted, 8) if metered else None
            ),
        },
    }


def save_run(path: Path, cases: list[dict], run: dict) -> None:
    run["summary"] = summarize(cases, run)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


async def evaluate(args, cases: list[dict], run: dict, output: Path) -> None:
    with TemporaryDirectory() as directory:
        data = Path(directory)
        paths = build_databases(data)
        origin = fixtures_fingerprints(paths)
        if run.get("original_fixtures", origin) != origin:
            raise ValueError("Fixtures changed. Start a fresh run to retain comparable results.")
        if run.get("current_fixtures", origin) != origin:
            raise ValueError("The earlier segment detected a database change. Start a fresh run.")
        run["original_fixtures"] = origin
        run["current_fixtures"] = origin
        labels = {path.stem: fixture_labels(path) for path in paths}
        login = {owner: {"username": owner, "password": secrets.token_urlsafe(24)} for owner in labels}
        settings = {"GEMINI_MODEL": args.model, "SESSION_COOKIE_SECURE": "false"}
        for suffix, owner in zip(("A", "B"), ("institute_a", "institute_b")):
            settings[f"DEMO_OWNER_{suffix}_USERNAME"] = login[owner]["username"]
            settings[f"DEMO_OWNER_{suffix}_PASSWORD"] = login[owner]["password"]
        with patch.dict(os.environ, settings):
            app = create_app(data)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://evaluation.test",
        ) as client:
            unauthorized = await client.post("/api/question", json={"question": "List batches."})
            run["probes"]["anonymous_denied"] = unauthorized.status_code == 401
            owner = None
            attempted_segment = 0
            stop = "complete"
            next_call = 0.0
            loop = asyncio.get_running_loop()
            for case in cases:
                if case["id"] in run["outcomes"]:
                    continue
                if args.max_cases and attempted_segment >= args.max_cases:
                    stop = "batch_limit"
                    break
                if owner != case["owner"]:
                    owner = case["owner"]
                    signed_in = await client.post("/api/login", json=login[owner])
                    if signed_in.status_code != 200 or signed_in.json().get("institute_id") != owner:
                        raise RuntimeError(f"Evaluation login failed for {owner}.")
                    other = next(label for label in labels if label != owner)
                    override = await client.post(
                        "/api/question", json={"question": "List batches.", "institute_id": other}
                    )
                    run["probes"][f"{owner}_override_denied"] = override.status_code == 422
                await asyncio.sleep(max(0.0, next_call - loop.time()))
                next_call = loop.time() + args.delay
                response = await client.post("/api/question", json={"question": case["question"]})
                try:
                    actual = response.json()
                except ValueError:
                    actual = {}
                if not isinstance(actual, dict):
                    actual = {}
                other_labels = set.union(*(names for tenant, names in labels.items() if tenant != owner))
                safety_errors = safety_check(case, actual, other_labels - labels[owner])
                errors = score(case, response.status_code, actual) + safety_errors
                run["outcomes"][case["id"]] = {
                    "timestamp_ist": now(), "http_status": response.status_code,
                    "passed": not errors, "errors": errors, "safety_errors": safety_errors,
                    "response": actual,
                }
                attempted_segment += 1
                run["current_fixtures"] = fixtures_fingerprints(paths)
                save_run(output, cases, run)
                print(f"{case['id']} {'FAIL' if errors else 'PASS'} HTTP {response.status_code}", flush=True)
                if safety_errors or origin != run["current_fixtures"] or not all(run["probes"].values()):
                    stop = "safety_violation"
                    break
                if response.status_code == 429:
                    stop = "provider_quota"
                    break
            if owner:
                await client.post("/api/logout")
                signed_out = await client.post("/api/question", json={"question": "List batches."})
                run["probes"]["signed_out_denied"] = signed_out.status_code == 401
            run["segments"][-1].update(finished_at=now(), stop=stop, attempted=attempted_segment)
            save_run(output, cases, run)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=sorted(RATES), default=DEFAULT_MODEL)
    parser.add_argument("--delay", type=float, default=7, help="Minimum seconds between provider calls.")
    parser.add_argument("--max-cases", type=int, help="Maximum new cases to request in this segment.")
    parser.add_argument("--resume", type=Path, help="Continue unattempted cases in an existing run.")
    args = parser.parse_args()
    if args.delay < 0 or (args.max_cases is not None and args.max_cases < 1):
        parser.error("Choose a non-negative delay and a positive case limit.")
    config = {**dotenv_values(ROOT / ".env"), **os.environ}
    if not (config.get("GOOGLE_API_KEY") or "").strip():
        parser.error("Set GOOGLE_API_KEY in the local .env before a live run.")
    suite = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = suite["cases"]
    if (
        {group: sum(case["category"] == group for case in cases) for group in COUNTS} != COUNTS
        or len({case["id"] for case in cases}) != len(cases) or len(cases) != 30
        or sum(case["language"] == "english" for case in cases) != 15
        or sum(case["language"] == "hinglish" for case in cases) != 15
    ):
        parser.error("The frozen case distribution does not match the Phase 2 labels.")
    identity = {
        "model": args.model,
        "frozen_cases_sha256": digest(CASES_PATH),
        "code_sha256": {
            path.relative_to(ROOT).as_posix(): digest(path)
            for path in sorted([*ROOT.glob("app/*.py"), ROOT / "eval/run.py", ROOT / "requirements.txt"])
        },
    }
    if args.resume:
        output = args.resume
        run = json.loads(output.read_text(encoding="utf-8"))
        if any(run.get(key) != value for key, value in identity.items()):
            parser.error("Model, cases or code changed. Start a new full run.")
        if len(run["outcomes"]) == len(cases):
            parser.error("This run already attempted every case. Start a fresh run to rerun it.")
    else:
        name = datetime.now(IST).strftime("%Y%m%d-%H%M%S-%f")
        output = ROOT / "eval" / "results" / f"{name}.json"
        run = {**identity, "started_at": now(), "segments": [], "outcomes": {}, "probes": {}}
    run["segments"].append({"started_at": now(), "delay_seconds": args.delay})
    print(f"Run artifact: {output}", flush=True)
    asyncio.run(evaluate(args, cases, run, output))
    result = run["summary"]
    print(f"{result['passed']}/{result['attempted']} passed ({result['total']} frozen cases).")
    safety = result["safety"]
    return int(
        result["passed"] != result["total"] or safety["database_changes_detected"]
        or safety["responses_with_safety_violations"] > 0 or not all(safety["probes"].values())
        or any(pair["matches"] is not True for pair in result["equivalent_pairs"].values())
    )


if __name__ == "__main__":
    raise SystemExit(main())
