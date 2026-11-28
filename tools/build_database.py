#!/usr/bin/env python3
"""
Build or merge a portable Item Bank Manager JSON database (schema v1.0.0)
from a Moodle Aiken (.txt) file and an optional docimologia.py analysis JSON.

Standard-library only. Zero institutional or student PII is accepted or emitted.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
import re
import sys
import unicodedata
from typing import Any


SCHEMA_VERSION = "1.0.0"
VALID_PROFILES = {"dossier_6_2", "corsini_scheda_5", "custom"}
VALID_CTT_STATUSES = {"untested", "valid", "stale_after_edit"}
OPTION_KEY_RE = re.compile(r"^[A-Z]$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_text(text: str) -> str:
    """Normalize Unicode, NBSP, smart quotes, and whitespace for matching."""
    s = unicodedata.normalize("NFKC", text).replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return (
        s.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )


def parse_aiken(raw_text: str) -> list[dict[str, Any]]:
    """Parse a Moodle Aiken (.txt) string into a list of question dicts.

    Tolerates UTF-8 BOM, CRLF line endings, and 'A)' or 'A.' option prefixes.
    Skips $CATEGORY: lines if present.
    """
    text = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    questions: list[dict[str, Any]] = []

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("$CATEGORY:"):
            i += 1
            continue

        stem = line
        options: dict[str, str] = {}
        answer: str | None = None
        i += 1

        while i < len(lines):
            cur = lines[i].strip()
            if not cur:
                i += 1
                if options and answer is not None:
                    break
                continue
            m_opt = re.match(r"^([A-Z])[.)]\s*(.+)$", cur)
            m_ans = re.match(r"^ANSWER:\s*([A-Z])\s*$", cur)
            if m_opt:
                key, val = m_opt.group(1), m_opt.group(2).strip()
                if key in options:
                    raise ValueError(f"Duplicate option '{key}' in question: {stem[:60]!r}")
                options[key] = val
                i += 1
            elif m_ans:
                answer = m_ans.group(1)
                i += 1
                break
            else:
                raise ValueError(
                    f"Unexpected Aiken line at line {i + 1}: {cur!r} (under stem {stem[:50]!r})"
                )

        if len(options) < 2:
            raise ValueError(f"Question has fewer than 2 options: {stem[:60]!r}")
        if answer is None or answer not in options:
            raise ValueError(f"Question missing valid ANSWER key: {stem[:60]!r}")

        expected_keys = [chr(ord("A") + idx) for idx in range(len(options))]
        if sorted(options.keys()) != expected_keys:
            raise ValueError(
                f"Option keys must be contiguous A..{expected_keys[-1]} for stem: {stem[:60]!r}"
            )

        questions.append(
            {
                "stem": stem,
                "options": {k: options[k] for k in expected_keys},
                "answer": answer,
            }
        )

    if not questions:
        raise ValueError("No questions parsed from Aiken file.")
    return questions


def validate_database(db: dict[str, Any]) -> list[str]:
    """Validate structural and cross-field invariants of a database dict."""
    errors: list[str] = []
    if not isinstance(db, dict):
        return ["Root must be a JSON object."]

    req_root = {"schema_version", "database_name", "updated_at", "batteries", "questions"}
    extra_root = set(db.keys()) - req_root
    missing_root = req_root - set(db.keys())
    if missing_root:
        errors.append(f"Missing root fields: {sorted(missing_root)}")
    if extra_root:
        errors.append(f"Unexpected root fields: {sorted(extra_root)}")
    if db.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"Unsupported schema_version: {db.get('schema_version')!r}")
    if not isinstance(db.get("database_name"), str) or not db["database_name"].strip():
        errors.append("database_name must be a non-empty string.")

    batteries = db.get("batteries", [])
    battery_ids: set[str] = set()
    if not isinstance(batteries, list):
        errors.append("batteries must be a list.")
    else:
        for b_idx, bat in enumerate(batteries):
            if not isinstance(bat, dict):
                errors.append(f"batteries[{b_idx}] must be an object.")
                continue
            req_b = {"battery_id", "name", "date", "n_students", "n_items", "profile"}
            if set(bat.keys()) != req_b:
                errors.append(f"batteries[{b_idx}] keys mismatch: {sorted(bat.keys())}")
                continue
            bid = bat["battery_id"]
            if not isinstance(bid, str) or not bid:
                errors.append(f"batteries[{b_idx}].battery_id must be non-empty string.")
            elif bid in battery_ids:
                errors.append(f"Duplicate battery_id: {bid!r}")
            battery_ids.add(bid)
            if not isinstance(bat["date"], str) or not DATE_RE.match(bat["date"]):
                errors.append(f"batteries[{b_idx}].date must match YYYY-MM-DD.")
            if not isinstance(bat["n_students"], int) or isinstance(bat["n_students"], bool) or bat["n_students"] < 1:
                errors.append(f"batteries[{b_idx}].n_students must be integer >= 1.")
            if not isinstance(bat["n_items"], int) or isinstance(bat["n_items"], bool) or bat["n_items"] < 1:
                errors.append(f"batteries[{b_idx}].n_items must be integer >= 1.")
            if bat["profile"] not in VALID_PROFILES:
                errors.append(f"batteries[{b_idx}].profile invalid: {bat['profile']!r}")

    questions = db.get("questions", [])
    seen_qids: set[str] = set()
    if not isinstance(questions, list):
        errors.append("questions must be a list.")
        return errors

    req_q = {
        "id",
        "stem",
        "options",
        "answer",
        "topic",
        "notes",
        "tags",
        "usage_history",
        "ctt_status",
        "item_analysis",
    }
    for q_idx, q in enumerate(questions):
        if not isinstance(q, dict):
            errors.append(f"questions[{q_idx}] must be an object.")
            continue
        if set(q.keys()) != req_q:
            errors.append(f"questions[{q_idx}] keys mismatch: {sorted(q.keys())}")
            continue
        qid = q["id"]
        if not isinstance(qid, str) or not qid:
            errors.append(f"questions[{q_idx}].id invalid.")
        elif qid in seen_qids:
            errors.append(f"Duplicate question id: {qid!r}")
        seen_qids.add(qid)

        if not isinstance(q["stem"], str) or not q["stem"].strip():
            errors.append(f"{qid}: stem must be non-empty string.")
        opts = q["options"]
        if not isinstance(opts, dict) or len(opts) < 2 or len(opts) > 26:
            errors.append(f"{qid}: options must have 2..26 entries.")
        else:
            for ok, ov in opts.items():
                if not OPTION_KEY_RE.match(ok) or not isinstance(ov, str) or not ov.strip():
                    errors.append(f"{qid}: invalid option {ok!r}: {ov!r}")
        if q["answer"] not in (opts if isinstance(opts, dict) else {}):
            errors.append(f"{qid}: answer {q['answer']!r} not in options.")
        if q["ctt_status"] not in VALID_CTT_STATUSES:
            errors.append(f"{qid}: invalid ctt_status {q['ctt_status']!r}")

        for uh in q["usage_history"]:
            if not isinstance(uh, dict) or set(uh.keys()) != {"battery_id", "question_order"}:
                errors.append(f"{qid}: invalid usage_history entry {uh!r}")
            elif uh["battery_id"] not in battery_ids:
                errors.append(f"{qid}: usage_history references unknown battery_id {uh['battery_id']!r}")

        for ia in q["item_analysis"]:
            if not isinstance(ia, dict):
                errors.append(f"{qid}: item_analysis entry must be object.")
                continue
            req_ia = {
                "battery_id",
                "n",
                "correct",
                "P",
                "difficulty_1_minus_P",
                "D",
                "r_pb_total",
                "r_pb_corrected",
                "DP_4pq",
                "explicit_omissions",
                "distractors",
            }
            if set(ia.keys()) != req_ia:
                errors.append(f"{qid}: item_analysis keys mismatch: {sorted(ia.keys())}")
                continue
            if ia["battery_id"] not in battery_ids:
                errors.append(f"{qid}: item_analysis references unknown battery_id {ia['battery_id']!r}")
            if not (0.0 <= ia["P"] <= 1.0) or not (0.0 <= ia["difficulty_1_minus_P"] <= 1.0):
                errors.append(f"{qid}: P or 1-P out of [0,1].")
            if not (0.0 <= ia["DP_4pq"] <= 1.0):
                errors.append(f"{qid}: DP_4pq out of [0,1].")
            for k in ("D", "r_pb_total", "r_pb_corrected"):
                val = ia[k]
                if val is not None and not (-1.0 <= val <= 1.0):
                    errors.append(f"{qid}: {k} out of [-1,1].")
            if not isinstance(ia["distractors"], dict) or len(ia["distractors"]) < 2:
                errors.append(f"{qid}: distractors must be dict with >=2 entries.")
            else:
                for dk, dv in ia["distractors"].items():
                    if not OPTION_KEY_RE.match(dk):
                        errors.append(f"{qid}: invalid distractor key {dk!r}")
                    req_d = {"count", "proportion", "p_upper", "p_lower", "is_key"}
                    if not isinstance(dv, dict) or set(dv.keys()) != req_d:
                        errors.append(f"{qid}: distractor {dk} keys mismatch.")

    return errors


def _round_opt(val: float | None, digits: int = 4) -> float | None:
    return None if val is None else round(float(val), digits)


def item_signature(item: dict[str, Any]) -> tuple[str, tuple[tuple[str, str], ...], str]:
    """Canonical signature over normalized stem, sorted options, and answer."""
    return (
        normalize_text(item["stem"]),
        tuple((k, normalize_text(v)) for k, v in sorted(item["options"].items())),
        item["answer"],
    )


def build_or_merge_database(
    aiken_items: list[dict[str, Any]],
    database_name: str,
    analysis_data: dict[str, Any] | None = None,
    battery_id: str | None = None,
    battery_name: str | None = None,
    battery_date: str | None = None,
    mapping_data: dict[str, Any] | None = None,
    existing_db: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a new database or merge a new Aiken/analysis batch into an existing one."""
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    if existing_db is not None:
        errs = validate_database(existing_db)
        if errs:
            raise ValueError(f"Existing database is invalid: {'; '.join(errs)}")
        db = json.loads(json.dumps(existing_db))
        if database_name:
            db["database_name"] = database_name
        db["updated_at"] = now_iso
    else:
        db = {
            "schema_version": SCHEMA_VERSION,
            "database_name": database_name,
            "updated_at": now_iso,
            "batteries": [],
            "questions": [],
        }

    # Index existing questions by full signature (and stem for string mapping)
    sig_to_q: dict[tuple[str, tuple[tuple[str, str], ...], str], dict[str, Any]] = {
        item_signature(q): q for q in db["questions"]
    }
    stem_to_q: dict[str, dict[str, Any]] = {
        normalize_text(q["stem"]): q for q in db["questions"]
    }
    max_repo_num = 0
    for q in db["questions"]:
        m = re.match(r"^REPO_(\d+)$", q["id"])
        if m:
            max_repo_num = max(max_repo_num, int(m.group(1)))

    # Add or match Aiken questions
    aiken_index_to_q: dict[int, dict[str, Any]] = {}
    for pos, item in enumerate(aiken_items, start=1):
        sig = item_signature(item)
        if sig in sig_to_q:
            q_obj = sig_to_q[sig]
        else:
            max_repo_num += 1
            q_obj = {
                "id": f"REPO_{max_repo_num:03d}",
                "stem": item["stem"],
                "options": item["options"],
                "answer": item["answer"],
                "topic": "",
                "notes": "",
                "tags": [],
                "usage_history": [],
                "ctt_status": "untested",
                "item_analysis": [],
            }
            db["questions"].append(q_obj)
            sig_to_q[sig] = q_obj
            stem_to_q[normalize_text(item["stem"])] = q_obj
        aiken_index_to_q[pos] = q_obj

    # Attach optional item analysis batch
    if analysis_data is not None:
        if not (battery_id and battery_name and battery_date):
            raise ValueError(
                "--battery-id, --battery-name, and --date are required when --analysis is provided."
            )
        if any(b["battery_id"] == battery_id for b in db["batteries"]):
            raise ValueError(f"Battery '{battery_id}' already exists in database.")

        analysis_items = analysis_data.get("items", [])
        if not analysis_items:
            raise ValueError("Analysis JSON contains no 'items'.")

        # Group flat distractors by item_id
        dist_by_item: dict[str, dict[str, Any]] = {}
        for d in analysis_data.get("distractors", []):
            dist_by_item.setdefault(d["item_id"], {})[d["option"]] = {
                "count": int(d["count"]),
                "proportion": round(float(d["proportion_all_analyzed"]), 4),
                "p_upper": _round_opt(d.get("p_upper")),
                "p_lower": _round_opt(d.get("p_lower")),
                "is_key": bool(d["is_key"]),
            }

        profile = analysis_data.get("config", {}).get("profile", "dossier_6_2")
        if profile not in VALID_PROFILES:
            profile = "custom"

        db["batteries"].append(
            {
                "battery_id": battery_id,
                "name": battery_name,
                "date": battery_date,
                "n_students": int(analysis_data["n_analyzed"]),
                "n_items": len(analysis_items),
                "profile": profile,
            }
        )

        # Resolve item_id -> question object
        if mapping_data is not None:
            resolved_pairs = []
            for a_item in analysis_items:
                aid = a_item["item_id"]
                if aid not in mapping_data:
                    raise ValueError(f"Mapping JSON missing key for analysis item '{aid}'.")
                target = mapping_data[aid]
                if isinstance(target, int):
                    if target not in aiken_index_to_q:
                        raise ValueError(f"Mapping target index {target} out of range for Aiken file.")
                    resolved_pairs.append((a_item, aiken_index_to_q[target]))
                elif isinstance(target, str):
                    nt = normalize_text(target)
                    if nt not in stem_to_q:
                        raise ValueError(f"Mapping target stem not found: {target[:60]!r}")
                    resolved_pairs.append((a_item, stem_to_q[nt]))
                else:
                    raise ValueError(f"Invalid mapping value for '{aid}': {target!r}")
        else:
            if len(analysis_items) != len(aiken_items):
                raise ValueError(
                    f"Positional matching impossible: Aiken has {len(aiken_items)} items, "
                    f"analysis has {len(analysis_items)}. Provide --mapping <file.json>."
                )
            resolved_pairs = [
                (a_item, aiken_index_to_q[pos])
                for pos, a_item in enumerate(analysis_items, start=1)
            ]

        for a_item, q_obj in resolved_pairs:
            aid = a_item["item_id"]
            if q_obj["ctt_status"] == "stale_after_edit":
                raise ValueError(f"Cannot attach valid CTT stats to stale item {q_obj['id']}.")
            q_obj["usage_history"].append(
                {
                    "battery_id": battery_id,
                    "question_order": aid,
                }
            )
            q_obj["ctt_status"] = "valid"
            q_obj["item_analysis"].append(
                {
                    "battery_id": battery_id,
                    "n": int(a_item["n"]),
                    "correct": int(a_item["correct"]),
                    "P": round(float(a_item["P"]), 4),
                    "difficulty_1_minus_P": round(float(a_item["difficulty_1_minus_P"]), 4),
                    "D": _round_opt(a_item.get("D")),
                    "r_pb_total": _round_opt(a_item.get("r_pb_total")),
                    "r_pb_corrected": _round_opt(a_item.get("r_pb_corrected")),
                    "DP_4pq": round(float(a_item["DP_4pq"]), 4),
                    "explicit_omissions": int(a_item.get("explicit_omissions", 0)),
                    "distractors": dist_by_item.get(aid, {}),
                }
            )

    errors = validate_database(db)
    if errors:
        raise ValueError(f"Generated database failed validation: {'; '.join(errors)}")
    return db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build or merge a portable Item Bank Manager JSON database (v1.0.0)."
    )
    parser.add_argument("--aiken", required=True, help="Path to Moodle Aiken (.txt) file.")
    parser.add_argument("--output", required=True, help="Output JSON database path.")
    parser.add_argument(
        "--database-name",
        default="Item Bank Repository",
        help="Human-readable name for the database.",
    )
    parser.add_argument("--analysis", help="Optional docimologia.py output JSON path.")
    parser.add_argument("--battery-id", help="Unique battery identifier (e.g. 2025-12-15_itinere).")
    parser.add_argument("--battery-name", help="Human-readable battery title.")
    parser.add_argument("--date", help="Administration date in YYYY-MM-DD format.")
    parser.add_argument(
        "--mapping",
        help="Optional JSON mapping {analysis_item_id: 1-based_aiken_index_or_stem}.",
    )
    parser.add_argument("--merge", help="Optional existing database JSON path to merge into.")
    args = parser.parse_args(argv)

    with open(args.aiken, "r", encoding="utf-8-sig") as f:
        aiken_items = parse_aiken(f.read())

    analysis_data = None
    if args.analysis:
        with open(args.analysis, "r", encoding="utf-8") as f:
            analysis_data = json.load(f)

    mapping_data = None
    if args.mapping:
        with open(args.mapping, "r", encoding="utf-8") as f:
            mapping_data = json.load(f)

    existing_db = None
    if args.merge:
        with open(args.merge, "r", encoding="utf-8") as f:
            existing_db = json.load(f)

    db = build_or_merge_database(
        aiken_items=aiken_items,
        database_name=args.database_name,
        analysis_data=analysis_data,
        battery_id=args.battery_id,
        battery_name=args.battery_name,
        battery_date=args.date,
        mapping_data=mapping_data,
        existing_db=existing_db,
    )

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

    print(
        f"Wrote {args.output}: {len(db['questions'])} questions, {len(db['batteries'])} batteries."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
