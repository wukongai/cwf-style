"""Standalone deterministic contracts for cwf-personal-style-profile/v2 and cwf-personal-style-library/v1."""
from __future__ import annotations

import datetime
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
from typing import Any

PROFILE_SCHEMA = "cwf-personal-style-profile/v2"
LIBRARY_SCHEMA = "cwf-personal-style-library/v1"
LAYERS = ("composition", "narrator", "language")
DNA_DIMENSIONS = (
    "composition",
    "narrator",
    "rhetoric",
    "lexicon_and_allusion",
    "syntax_and_rhythm",
    "boundaries_and_taboos",
)
RULE_LAYERS = ("common", "source_genre_specific", "target_track_adaptation")
CONTRAST_MARKERS = ("普通", "适量", "过量")
ENTRY_REQUIRED = {
    "profile_id", "display_name", "version", "mode", "status", "applicable_genres",
    "target_templates_compatibility", "profile_path", "expression_path",
    "content_sha256", "summary", "transfer_redlines", "limitations",
}
ENTRY_OPTIONAL = {"expression_sha256", "preview_path", "updated_at"}
MODE_ALLOWED_STATUS = {
    "personal": ("draft", "confirmed", "archived"),
    "public_author_research": ("draft", "research_trial", "archived"),
}
CALLABLE_STATUS = {"confirmed", "research_trial"}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class PersonalContractError(ValueError):
    pass


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise PersonalContractError(msg)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX64.match(value))


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _labels(value: Any, allow_empty: bool = False) -> bool:
    return (
        isinstance(value, list)
        and (allow_empty or bool(value))
        and all(_text(x) for x in value)
        and len(set(value)) == len(value)
    )


def _fields(obj: Any, required: set[str], code: str, optional: set[str] | None = None) -> None:
    _need(isinstance(obj, dict), code)
    keys = set(obj)
    allowed = required | (optional or set())
    _need(required <= keys and keys <= allowed, code)


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise PersonalContractError("duplicate_json_key")
        out[k] = v
    return out


def _no_nonfinite(token: str) -> Any:
    raise PersonalContractError(f"nonfinite_json_number:{token}")


def parse_strict_json(raw: str) -> Any:
    try:
        obj = json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_nonfinite)
    except PersonalContractError:
        raise
    except (ValueError, TypeError, RecursionError) as exc:
        raise PersonalContractError("malformed_json") from exc
    return obj


def freeze_sha256(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _check_finite_metrics(metrics: Any) -> None:
    _need(isinstance(metrics, dict), "invalid_language_dna")
    for k, v in metrics.items():
        _need(_text(k), "invalid_language_dna")
        if isinstance(v, float):
            _need(math.isfinite(v), "nonfinite_metric")


def _check_source_guard(value: dict[str, Any]) -> int:
    _need(_sha(value["dependency_fingerprint"]), "invalid_dependency_fingerprint")
    _fields(value["source_checks"], {"preflight", "corpus", "profile"}, "personal_source_unchecked")
    _need(
        value["source_checks"] == {"preflight": "dependency_ready", "corpus": "checked", "profile": "checked"},
        "personal_source_unchecked",
    )
    guard = value["source_guard"]
    _fields(guard, {"operation", "status", "source_fingerprint", "guard_report"}, "personal_source_unchecked", {"utility_claim"})
    _need(
        guard["operation"] == "profile"
        and guard["status"] == "checked"
        and guard["source_fingerprint"] == value["dependency_fingerprint"]
        and guard.get("utility_claim", False) is False,
        "personal_source_unchecked",
    )
    report = guard["guard_report"]
    _need(
        isinstance(report, dict)
        and report.get("passed") is True
        and report.get("issues") == []
        and type(report.get("rule_count")) is int
        and report["rule_count"] >= 1
        and report.get("utility_claim") is False,
        "personal_source_unchecked",
    )
    return report["rule_count"]


def _check_source_rules(rules: Any, scope: list[str], expected_count: int) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    _need(isinstance(rules, list) and bool(rules), "invalid_source_rule")
    _need(len(rules) == expected_count, "source_rule_count_mismatch")
    by_id: dict[str, dict[str, Any]] = {}
    layer_counts = {layer: 0 for layer in RULE_LAYERS}
    for rule in rules:
        _fields(rule, {"id", "instruction", "scope", "status", "layer", "evidence_count", "counterevidence_count"}, "invalid_source_rule")
        _need(_text(rule["id"]) and rule["id"] not in by_id and _text(rule["instruction"]), "invalid_source_rule")
        _need(rule["scope"] == "common" or rule["scope"] in scope, "invalid_source_rule")
        _need(rule["status"] in ("tentative", "observed", "confirmed", "preferred"), "invalid_source_rule")
        _need(rule["layer"] in RULE_LAYERS, "invalid_source_rule")
        _need(
            type(rule["evidence_count"]) is int
            and rule["evidence_count"] >= 0
            and type(rule["counterevidence_count"]) is int
            and rule["counterevidence_count"] >= 0,
            "invalid_source_rule",
        )
        _need(rule["status"] == "preferred" or rule["evidence_count"] >= 1, "invalid_source_rule")
        _need(rule["status"] not in ("observed", "confirmed") or rule["evidence_count"] >= 2, "invalid_source_rule")
        by_id[rule["id"]] = rule
        layer_counts[rule["layer"]] += 1
    return by_id, layer_counts


def _check_expression_and_bindings(value: dict[str, Any], source_rules: dict[str, dict[str, Any]]) -> set[str]:
    expression = value["expression"]
    _fields(expression, {"genre", "operations", "sections", "synthetic_examples"}, "invalid_expression")
    _need(expression["genre"] == value["target_genre"], "genre_mismatch")

    ops = expression["operations"]
    _need(isinstance(ops, list) and bool(ops), "invalid_operation")
    op_by_id: dict[str, dict[str, Any]] = {}
    for op in ops:
        _fields(op, {"id", "instruction", "function", "boundary", "misuse"}, "invalid_operation")
        _need(all(_text(op[k]) for k in ("id", "instruction", "function", "boundary", "misuse")), "invalid_operation")
        _need(op["id"] not in op_by_id, "duplicate_operation")
        op_by_id[op["id"]] = op

    examples = expression["synthetic_examples"]
    _need(isinstance(examples, list) and bool(examples), "invalid_synthetic_example")
    ex_by_id: dict[str, dict[str, Any]] = {}
    for ex in examples:
        _fields(ex, {"id", "function", "kind", "text"}, "invalid_synthetic_example")
        _need(
            all(_text(ex[k]) for k in ("id", "function", "text"))
            and ex["kind"] == "synthetic"
            and ex["id"] not in ex_by_id,
            "invalid_synthetic_example",
        )
        _need(all(marker in ex["text"] for marker in CONTRAST_MARKERS), "contrast_triad_required")
        ex_by_id[ex["id"]] = ex

    sections = expression["sections"]
    _need(
        isinstance(sections, list)
        and len(sections) == len(LAYERS)
        and all(isinstance(s, dict) and _text(s.get("layer")) for s in sections)
        and {s["layer"] for s in sections} == set(LAYERS),
        "incomplete_expression_layers",
    )
    used_ops: set[str] = set()
    used_examples: set[str] = set()
    for section in sections:
        _fields(section, {"layer", "text", "operation_ids", "example_ids"}, "invalid_section")
        _need(_text(section["text"]), "invalid_section")
        _need(_labels(section["operation_ids"], allow_empty=False), "invalid_section")
        _need(_labels(section["example_ids"], allow_empty=False), "section_example_required")
        _need(all(oid in op_by_id for oid in section["operation_ids"]), "unknown_section_operation")
        _need(all(eid in ex_by_id for eid in section["example_ids"]), "unknown_section_example")
        sec_funcs = {op_by_id[oid]["function"] for oid in section["operation_ids"]}
        _need(all(ex_by_id[eid]["function"] in sec_funcs for eid in section["example_ids"]), "example_function_mismatch")
        used_ops.update(section["operation_ids"])
        used_examples.update(section["example_ids"])
    _need(used_ops == set(op_by_id), "unreferenced_operation")
    _need(used_examples == set(ex_by_id), "unreferenced_example")

    bindings = value["operation_rule_bindings"]
    _need(isinstance(bindings, list) and bool(bindings), "unmapped_expression_operation")
    seen_ops: set[str] = set()
    bound_rules: set[str] = set()
    for binding in bindings:
        _fields(binding, {"operation_id", "source_rule_ids"}, "unmapped_expression_operation")
        op_id = binding["operation_id"]
        _need(_text(op_id) and op_id in op_by_id and op_id not in seen_ops, "unmapped_expression_operation")
        _need(_labels(binding["source_rule_ids"]) and all(rid in source_rules for rid in binding["source_rule_ids"]), "unmapped_expression_operation")
        seen_ops.add(op_id)
        bound_rules.update(binding["source_rule_ids"])
    _need(seen_ops == set(op_by_id), "unmapped_expression_operation")
    return bound_rules


def _check_transfer_policy(policy: Any, source_rules: dict[str, dict[str, Any]], bound_rules: set[str]) -> tuple[int, int]:
    _fields(
        policy,
        {
            "anti_ai_contamination",
            "common_foundation_summary",
            "source_genre_specific_summary",
            "target_track_adaptation_summary",
            "negative_transfer_redlines",
            "excluded_source_rules",
        },
        "invalid_transfer_policy",
    )
    anti_ai = policy["anti_ai_contamination"]
    _fields(anti_ai, {"eligible_authorship", "excluded_materials_summary", "holdout_isolated"}, "invalid_transfer_policy")
    _need(
        _labels(anti_ai["eligible_authorship"])
        and set(anti_ai["eligible_authorship"]).issubset({"human_original", "human_heavy_edit"}),
        "ai_contaminated_authorship",
    )
    _need(_text(anti_ai["excluded_materials_summary"]), "invalid_transfer_policy")
    _need(anti_ai["holdout_isolated"] is True, "holdout_contaminated")
    _need(
        all(_text(policy[k]) for k in ("common_foundation_summary", "source_genre_specific_summary", "target_track_adaptation_summary")),
        "invalid_transfer_policy",
    )
    _need(_labels(policy["negative_transfer_redlines"]), "transfer_redlines_required")
    excluded = policy["excluded_source_rules"]
    _need(isinstance(excluded, list), "invalid_transfer_policy")
    excluded_ids: set[str] = set()
    for item in excluded:
        _fields(item, {"rule_id", "reason"}, "invalid_transfer_policy")
        rid = item["rule_id"]
        _need(_text(rid) and rid in source_rules and rid not in excluded_ids and rid not in bound_rules and _text(item["reason"]), "invalid_transfer_policy")
        excluded_ids.add(rid)
    _need((bound_rules | excluded_ids) == set(source_rules), "unaccounted_source_rule")
    return len(excluded_ids), len(policy["negative_transfer_redlines"])


def _check_language_dna(dna: Any, source_rules: dict[str, dict[str, Any]]) -> dict[str, str]:
    _need(isinstance(dna, dict) and set(dna) == set(DNA_DIMENSIONS), "incomplete_language_dna")
    coverage: dict[str, str] = {}
    for key in DNA_DIMENSIONS:
        dim = dna[key]
        _need(isinstance(dim, dict) and dim.get("status") in ("evidenced", "insufficient_evidence"), "invalid_language_dna")
        if dim["status"] == "insufficient_evidence":
            _fields(dim, {"status", "gap_reason", "next_evidence_needed"}, "invalid_dna_gap_declaration")
            _need(_text(dim["gap_reason"]) and _text(dim["next_evidence_needed"]), "invalid_dna_gap_declaration")
        elif key == "composition":
            _fields(dim, {"status", "source_rule_ids", "opening_entry", "progression_chain", "transition_and_callback", "ending_closure"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            _need(all(_text(dim[k]) for k in ("opening_entry", "progression_chain", "transition_and_callback", "ending_closure")), "invalid_language_dna")
        elif key == "narrator":
            _fields(dim, {"status", "source_rule_ids", "perspective_and_switches", "reader_distance", "stance_and_emotion", "tone_axes", "adjacent_distinctions"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            _need(all(_text(dim[k]) for k in ("perspective_and_switches", "reader_distance", "stance_and_emotion")), "invalid_language_dna")
            _need(_labels(dim["tone_axes"]) and isinstance(dim["adjacent_distinctions"], list) and bool(dim["adjacent_distinctions"]), "invalid_language_dna")
            for entry in dim["adjacent_distinctions"]:
                _fields(entry, {"trait", "not_this", "distinction"}, "invalid_language_dna")
                _need(all(_text(entry[k]) for k in ("trait", "not_this", "distinction")), "invalid_language_dna")
        elif key == "rhetoric":
            _fields(dim, {"status", "source_rule_ids", "devices"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            _need(isinstance(dim["devices"], list) and bool(dim["devices"]), "invalid_language_dna")
            for dev in dim["devices"]:
                _fields(dev, {"name", "mechanism", "misuse_boundary"}, "invalid_language_dna")
                _need(all(_text(dev[k]) for k in ("name", "mechanism", "misuse_boundary")), "invalid_language_dna")
        elif key == "lexicon_and_allusion":
            _fields(dim, {"status", "source_rule_ids", "register_layers", "collocation_rules", "cross_genre_scale"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            layers = dim["register_layers"]
            _need(isinstance(layers, dict) and bool(layers) and all(_text(k) and _text(v) for k, v in layers.items()), "invalid_language_dna")
            _need(_text(dim["collocation_rules"]) and _text(dim["cross_genre_scale"]), "invalid_language_dna")
        elif key == "syntax_and_rhythm":
            _fields(dim, {"status", "source_rule_ids", "sentence_patterns", "parenthetical_asides", "parallelism_conditions", "quantitative_observations"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            _need(all(_text(dim[k]) for k in ("sentence_patterns", "parenthetical_asides", "parallelism_conditions")), "invalid_language_dna")
            obs = dim["quantitative_observations"]
            _fields(obs, {"scope", "usage_policy", "metrics", "note"}, "invalid_language_dna")
            _need(obs["scope"] == "development_only", "invalid_language_dna")
            _need(obs["usage_policy"] == "observation_only", "observation_only_required")
            _check_finite_metrics(obs["metrics"])
            _need(_text(obs["note"]), "invalid_language_dna")
        elif key == "boundaries_and_taboos":
            _fields(dim, {"status", "source_rule_ids", "taboos"}, "invalid_language_dna")
            _need(_labels(dim["source_rule_ids"]) and all(r in source_rules for r in dim["source_rule_ids"]), "invalid_language_dna")
            _need(isinstance(dim["taboos"], list) and bool(dim["taboos"]), "invalid_language_dna")
            for item in dim["taboos"]:
                _fields(item, {"item", "evidence_basis", "boundary"}, "invalid_language_dna")
                _need(item["evidence_basis"] in ("counterevidence", "user_preference"), "invalid_taboo_evidence_basis")
                _need(_text(item["item"]) and _text(item["boundary"]), "invalid_language_dna")
        coverage[key] = dim["status"]
    return coverage


def validate_personal_profile(value: Any) -> dict[str, Any]:
    required = {
        "schema_version", "mode", "id", "version", "status", "confirmed_by_user", "confirmation_ref",
        "scope", "target_genre", "dependency_fingerprint", "source_checks", "source_guard",
        "source_rules", "operation_rule_bindings", "language_dna", "transfer_policy", "expression",
    }
    _need(isinstance(value, dict), "invalid_personal_profile")
    _need(value.get("schema_version") == PROFILE_SCHEMA, "invalid_personal_profile_schema")
    _fields(value, required, "invalid_personal_profile")
    _need(
        value["mode"] == "personal"
        and _text(value["id"])
        and _text(value["version"])
        and _labels(value["scope"])
        and _text(value["target_genre"])
        and value["target_genre"] in value["scope"],
        "invalid_personal_profile",
    )
    _need(value["status"] in ("proposed", "confirmed") and type(value["confirmed_by_user"]) is bool, "invalid_personal_profile")
    if value["status"] == "confirmed":
        _need(value["confirmed_by_user"] is True and _text(value["confirmation_ref"]), "personal_expression_unconfirmed")
    else:
        _need(value["confirmed_by_user"] is False and value["confirmation_ref"] is None, "personal_expression_unconfirmed")

    expected_rule_count = _check_source_guard(value)
    source_rules, layer_counts = _check_source_rules(value["source_rules"], value["scope"], expected_rule_count)
    bound_rules = _check_expression_and_bindings(value, source_rules)
    excluded_count, redline_count = _check_transfer_policy(value["transfer_policy"], source_rules, bound_rules)
    dna_coverage = _check_language_dna(value["language_dna"], source_rules)

    content_sha = freeze_sha256(value)
    expression_sha = freeze_sha256(value["expression"])
    return {
        "status": "personal_profile_checked",
        "profile_id": value["id"],
        "version": value["version"],
        "profile_status": value["status"],
        "target_genre": value["target_genre"],
        "ready_for_prepare": value["status"] == "confirmed",
        "content_sha256": content_sha,
        "expression_sha256": expression_sha,
        "profile_ref": {"id": value["id"], "version": value["version"], "content_sha256": content_sha},
        "dna_coverage": dna_coverage,
        "layer_summary": {
            **layer_counts,
            "excluded_source_rules": excluded_count,
            "negative_transfer_redlines": redline_count,
        },
        "utility_claim": False,
    }


def _safe_relative(raw: Any) -> bool:
    if not _text(raw) or "\\" in raw or "\0" in raw or re.match(r"^[A-Za-z]:", raw):
        return False
    posix = PurePosixPath(raw)
    return bool(posix.parts) and not posix.is_absolute() and ".." not in posix.parts


def _resolve_in_root(root: Path, rel_path: str) -> Path:
    candidate = root / PurePosixPath(rel_path)
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        resolved = None
    if resolved is None:
        try:
            if candidate.is_symlink() or not candidate.resolve().is_relative_to(root):
                _need(False, "index_path_escape")
        except (OSError, RuntimeError):
            _need(False, "index_path_escape")
        _need(False, "index_file_missing")
    _need(resolved.is_relative_to(root) and resolved.is_file(), "index_path_escape")
    return resolved


def _read_strict_json_file(path: Path) -> dict[str, Any]:
    try:
        obj = parse_strict_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PersonalContractError("index_file_missing") from exc
    _need(isinstance(obj, dict), "malformed_index_target")
    return obj


def _verify_entry_files(root: Path, entry: dict[str, Any]) -> None:
    profile_file = _resolve_in_root(root, entry["profile_path"])
    expr_file = _resolve_in_root(root, entry["expression_path"])
    if "preview_path" in entry:
        _resolve_in_root(root, entry["preview_path"])
    profile_obj = _read_strict_json_file(profile_file)
    expr_obj = _read_strict_json_file(expr_file)
    _need(freeze_sha256(profile_obj) == entry["content_sha256"], "content_sha256_mismatch")
    _need(
        profile_obj.get("id") == entry["profile_id"]
        and profile_obj.get("version") == entry["version"]
        and profile_obj.get("mode") == entry["mode"],
        "entry_metadata_mismatch",
    )
    if "expression_sha256" in entry:
        _need(freeze_sha256(expr_obj) == entry["expression_sha256"], "expression_sha256_mismatch")
    if entry["status"] == "archived":
        return
    if entry["mode"] == "personal":
        checked = validate_personal_profile(profile_obj)
        expected_profile_status = "confirmed" if entry["status"] == "confirmed" else "proposed"
        _need(checked["profile_status"] == expected_profile_status, "entry_status_mismatch")
        _need(profile_obj["target_genre"] in entry["applicable_genres"], "expression_drift")
        _need(expr_obj == profile_obj["expression"], "expression_drift")
    else:
        _fields(expr_obj, {"genre", "operations", "sections", "synthetic_examples"}, "invalid_expression")
        _need(expr_obj["genre"] in entry["applicable_genres"], "expression_drift")


def validate_personal_library_index(value: Any, library_root: str | Path | None = None) -> dict[str, Any]:
    _fields(value, {"schema_version", "library_id", "updated_at", "default_policy", "entries"}, "invalid_library_index")
    _need(value["schema_version"] == LIBRARY_SCHEMA, "invalid_library_index_schema")
    _need(
        _text(value["library_id"])
        and _valid_date(value["updated_at"])
        and value["default_policy"] == "explicit_selection_or_none"
        and isinstance(value["entries"], list),
        "invalid_library_index",
    )

    root_resolved: Path | None = None
    if library_root is not None:
        try:
            root_resolved = Path(library_root).expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise PersonalContractError("invalid_library_root") from exc
        _need(root_resolved.is_dir(), "invalid_library_root")

    seen: set[tuple[str, str]] = set()
    counts = {"callable": 0, "draft": 0, "archived": 0}
    for entry in value["entries"]:
        _fields(entry, ENTRY_REQUIRED, "invalid_library_entry", ENTRY_OPTIONAL)
        _need(all(_text(entry[k]) for k in ("profile_id", "display_name", "version", "summary")), "invalid_library_entry")
        identity = (entry["profile_id"], entry["version"])
        _need(identity not in seen, "duplicate_library_entry")
        seen.add(identity)
        mode = entry["mode"]
        _need(mode in MODE_ALLOWED_STATUS, "invalid_library_entry")
        status = entry["status"]
        _need(status in MODE_ALLOWED_STATUS[mode], "invalid_entry_status")
        _need(_labels(entry["applicable_genres"]), "invalid_library_entry")
        compat = entry["target_templates_compatibility"]
        _fields(compat, {"compatible", "incompatible", "notes"}, "invalid_library_entry")
        _need(
            _labels(compat["compatible"], allow_empty=status not in CALLABLE_STATUS)
            and _labels(compat["incompatible"], allow_empty=True)
            and _text(compat["notes"]),
            "invalid_library_entry",
        )
        _need(not (set(compat["compatible"]) & set(compat["incompatible"])), "template_compatibility_conflict")
        _need(_safe_relative(entry["profile_path"]) and _safe_relative(entry["expression_path"]), "invalid_library_path")
        if "preview_path" in entry:
            _need(_safe_relative(entry["preview_path"]), "invalid_library_path")
        if "updated_at" in entry:
            _need(_valid_date(entry["updated_at"]), "invalid_library_entry")
        _need(_sha(entry["content_sha256"]), "invalid_library_entry")
        if "expression_sha256" in entry:
            _need(_sha(entry["expression_sha256"]), "invalid_library_entry")
        _need(_labels(entry["transfer_redlines"], allow_empty=status != "confirmed"), "transfer_redlines_required")
        _need(_labels(entry["limitations"]), "invalid_library_entry")

        if status in CALLABLE_STATUS:
            counts["callable"] += 1
        elif status == "draft":
            counts["draft"] += 1
        else:
            counts["archived"] += 1

        if root_resolved is not None:
            _verify_entry_files(root_resolved, entry)

    return {
        "status": "library_index_checked",
        "library_id": value["library_id"],
        "index_sha256": freeze_sha256(value),
        "entry_count": len(value["entries"]),
        "callable_count": counts["callable"],
        "draft_count": counts["draft"],
        "archived_count": counts["archived"],
        "files_verified": root_resolved is not None,
        "utility_claim": False,
    }
