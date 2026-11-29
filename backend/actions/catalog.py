"""Load and check a versioned action catalog, and project it to database rows."""

import json
import re
from datetime import date
from pathlib import Path

from . import facts as facts_module
from .schema_check import SchemaError, validate

CONFIG = Path(__file__).resolve().parents[1] / "config"
SCHEMA_PATH = CONFIG / "action_catalog.schema.json"
DRAFT_VERSION = "v1-draft.1"
CLAIMS = ("primary", "reported")
DIGIT = re.compile(r"[0-9]")


class CatalogError(ValueError):
    pass


def path_for(version: str) -> Path:
    return CONFIG / f"action_catalog.{version}.json"


def _leaves(condition: dict):
    for key in ("all", "any"):
        if key in condition:
            for child in condition[key]:
                yield from _leaves(child)
            return
    if "fact" in condition:
        yield condition


def _check_leaf(leaf: dict, scope: str) -> None:
    allowed = dict(facts_module.AREA_FACTS)
    if scope == "society":
        allowed.update(facts_module.SOCIETY_FACTS)
    name, op, value = leaf["fact"], leaf["op"], leaf["value"]
    if name not in allowed:
        raise CatalogError(f"fact {name} is not available in {scope} scope")
    if op == "in":
        values = value if isinstance(value, list) else []
        if not values or not all(allowed[name](item) for item in values):
            raise CatalogError(f"invalid list for {name}")
    elif not allowed[name](value):
        raise CatalogError(f"invalid value for {name}: {value!r}")
    if op in ("gte", "lt") and (isinstance(value, bool) or not isinstance(value, (int, float))):
        raise CatalogError(f"{op} needs a number for {name}")


def source_label(sources: list[dict]) -> str:
    levels = {source["verification"] for source in sources}
    return next((level for level in CLAIMS if level in levels), "general_guidance")


def check(catalog: dict) -> dict:
    """The catalog, if it passes the schema and the rules a schema cannot state."""
    try:
        validate(catalog, json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    except SchemaError as error:
        raise CatalogError(str(error)) from error

    sources = {source["source_id"]: source for source in catalog["sources"]}
    if len(sources) != len(catalog["sources"]):
        raise CatalogError("duplicate source id")
    for source in sources.values():
        level = source["verification"]
        if level == "reported" and source["reported_on"] is None:
            raise CatalogError(f"{source['source_id']}: a reported source needs its report date")
        if level != "reported" and source["reported_on"] is not None:
            raise CatalogError(f"{source['source_id']}: only reported sources carry a report date")
        if level == "primary" and source["year"] is None:
            raise CatalogError(f"{source['source_id']}: a primary source needs its year")
        if level == "unverified" and source["statement"] is not None:
            raise CatalogError(f"{source['source_id']}: an unverified source supports no statement")
        if source["reported_on"] is not None:
            try:
                date.fromisoformat(source["reported_on"])
            except ValueError as error:
                raise CatalogError(f"{source['source_id']}: invalid report date") from error

    ids = [action["action_id"] for action in catalog["actions"]]
    if len(set(ids)) != len(ids):
        raise CatalogError("duplicate action id")
    policy = catalog["policy"]
    for key in ("low_evidence_allowed", "medium_or_high_required"):
        if set(policy[key]) - set(ids):
            raise CatalogError(f"policy {key} names an unknown action")
    for action in catalog["actions"]:
        name = action["action_id"]
        if (name[0] == "B") != (action["audience"] == "water_board"):
            raise CatalogError(f"{name}: id prefix and audience disagree")
        if not action["scopes"]:
            raise CatalogError(f"{name}: no scope")
        if action["audience"] == "water_board" and set(action["scopes"]) != {"area"}:
            raise CatalogError(f"{name}: water-board actions are area scope only")
        if set(action["source_ids"]) - set(sources):
            raise CatalogError(f"{name}: unknown source")
        cited = [sources[key] for key in action["source_ids"]]
        reasons = []
        for scope, rule in action["scopes"].items():
            conditions = [clause["condition"] for clause in rule["when"]]
            if rule["exclude"] is not None:
                conditions.append(rule["exclude"])
            for condition in conditions:
                for leaf in _leaves(condition):
                    _check_leaf(leaf, scope)
            reasons += [clause["reason"] for clause in rule["when"]]
        if source_label(cited) == "general_guidance":
            shown = [action["title"], action["timing"] or "", *action["steps"], *reasons]
            if any(DIGIT.search(text) for text in shown):
                raise CatalogError(f"{name}: general guidance shows no numeric parameter")
    return catalog


def load(path: Path | str | None = None) -> dict:
    path = Path(path) if path else path_for(DRAFT_VERSION)
    catalog = check(json.loads(path.read_text(encoding="utf-8")))
    if path.name != f"action_catalog.{catalog['version']}.json":
        raise CatalogError("file name and catalog version disagree")
    return catalog


def database_rows(catalog: dict) -> list[dict]:
    """Proposed ``action_catalog`` rows, one per action and scope. Not loaded anywhere.

    A projection for review and tests; it also accepts drafts. Anything that
    writes to a database must use :func:`loadable_rows`.
    """
    sources = {source["source_id"]: source for source in catalog["sources"]}
    rows = []
    for action in catalog["actions"]:
        for scope in ("area", "society"):
            if scope not in action["scopes"]:
                continue
            rows.append({
                "version": catalog["version"], "action_id": action["action_id"], "scope": scope,
                "audience": action["audience"], "tier": action["tier"],
                "payload": {
                    "title": action["title"], "steps": action["steps"],
                    "timing": action["timing"], "effort_band": action["effort_band"],
                    "disclaimer": catalog["disclaimer"],
                    **action["scopes"][scope],
                    "sources": [sources[key] for key in action["source_ids"]],
                }})
    return rows


def loadable_rows(catalog: dict) -> list[dict]:
    """:func:`database_rows`, only for an approved catalog."""
    check(catalog)
    if catalog["status"] != "approved" or "draft" in catalog["version"]:
        raise CatalogError("a draft catalog is never loaded into a database")
    return database_rows(catalog)
