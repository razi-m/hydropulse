"""Deterministic Action Planner evaluation (TRD section 5.8; CT-07 proposal).

Order of work: conditions, exclusions, proportionality, ranking. Exclusions and
proportionality always win over conditions. Ranking per audience: highest
matched trigger level, then tier, then catalog order.
"""

from . import facts as facts_module
from .catalog import source_label

AUDIENCES = ("community", "water_board")


def holds(condition: dict, facts: dict) -> bool:
    """Whether a condition holds. A leaf on an unknown fact is false."""
    if "always" in condition:
        return True
    if "all" in condition:
        return all(holds(child, facts) for child in condition["all"])
    if "any" in condition:
        return any(holds(child, facts) for child in condition["any"])
    value = facts.get(condition["fact"])
    if value is None:
        return False
    op, target = condition["op"], condition["value"]
    if op == "eq":
        return value == target
    if op == "in":
        return value in target
    if op == "gte":
        return value >= target
    if op == "lt":
        return value < target
    raise ValueError(f"unknown operator: {op}")


def restrictions(policy: dict, facts: dict) -> list[str]:
    """Why only the low-evidence set may be shown. Empty when unrestricted."""
    found = []
    if facts["status"] == "insufficient_data":
        found.append("insufficient_data")
    band = facts.get("evidence_band")
    if band == "low":
        found.append("low_evidence")
    elif band is None:
        found.append("unknown_evidence")
    if facts["needs_verification"] and policy["pending_verification"] == "as_low":
        found.append("pending_verification")
    return found


def _limitations(facts: dict, scope: str, restricted: list[str], status: str) -> list[str]:
    found = ["general_guidance"]
    if status != "approved":
        found.append("catalog_not_approved")
    if restricted:
        found.append("restricted_to_low_evidence_set")
    if facts["needs_verification"]:
        found.append("watch_needs_verification")
    if facts.get("l0_stress") in (None, "not_assessable"):
        found.append("area_stress_not_assessed")
    if facts.get("exploitation_category") is None:
        found.append("exploitation_not_assessed")
    if facts.get("station_depth_m") is None:
        found.append("station_depth_unknown")
    found.append("flagged_readings_rule_not_evaluated")
    found.append("harvesting_volume_not_calculated")
    if scope == "society":
        found.append("based_on_entered_information")
    return found


def _plan(catalog: dict, scope: str, facts: dict) -> dict:
    policy = catalog["policy"]
    restricted = restrictions(policy, facts)
    sources = {source["source_id"]: source for source in catalog["sources"]}
    tiers = policy["tier_order"]
    matched = []
    for order, action in enumerate(catalog["actions"]):
        rule = action["scopes"].get(scope)
        if rule is None:
            continue
        clauses = [clause for clause in rule["when"] if holds(clause["condition"], facts)]
        if not clauses:
            continue
        if rule["exclude"] is not None and holds(rule["exclude"], facts):
            continue
        name = action["action_id"]
        if restricted and name not in policy["low_evidence_allowed"]:
            continue
        if (name in policy["medium_or_high_required"]
                and facts.get("evidence_band") not in ("medium", "high")):
            continue
        # max keeps the first of equal levels, so catalog clause order picks the reason.
        top = max(clauses, key=lambda clause: clause["level"])
        matched.append(((-top["level"], tiers.index(action["tier"]), order), action, top))

    plan = {"catalog_version": catalog["version"], "catalog_status": catalog["status"],
            "scope": scope, "disclaimer": catalog["disclaimer"], "restrictions": restricted,
            "limitations": _limitations(facts, scope, restricted, catalog["status"]),
            **{audience: [] for audience in AUDIENCES}}
    for _, action, clause in sorted(matched, key=lambda item: item[0]):
        listed = plan[action["audience"]]
        cited = [sources[key] for key in action["source_ids"]]
        rank = len(listed) + 1
        listed.append({
            "action_id": action["action_id"], "audience": action["audience"], "rank": rank,
            "visible": rank <= policy["visible_per_audience"], "tier": action["tier"],
            "title": action["title"], "reason": clause["reason"], "timing": action["timing"],
            "effort_band": action["effort_band"], "steps": list(action["steps"]),
            "source_label": source_label(cited), "sources": [dict(source) for source in cited]})
    plan["headline"] = plan["community"][0]["title"] if plan["community"] else None
    return plan


def evaluate_area(catalog: dict, facts: dict) -> dict:
    """The area plan for one station at issue time. Rejects society facts."""
    return _plan(catalog, "area", facts_module.area_facts(facts))


def evaluate_society(catalog: dict, area: dict, society: dict) -> dict:
    """The society plan. Reference behaviour for the browser (TypeScript) evaluator.

    Society inputs are private: the pipeline never calls this and stores nothing.
    """
    facts = {**facts_module.area_facts(area), **facts_module.society_facts(society)}
    return _plan(catalog, "society", facts)


def issued_rows(plan: dict) -> list[dict]:
    """Proposed ``issued_actions`` values for an area plan, without ``warning_id``.

    All ranked actions are stored, including those under "More steps".
    """
    if plan["scope"] != "area":
        raise ValueError("society plans are never stored")
    return [{"catalog_version": plan["catalog_version"], "action_id": card["action_id"],
             "audience": audience, "rank": card["rank"], "rendered_title": card["title"],
             "rendered_reason": card["reason"]}
            for audience in AUDIENCES for card in plan[audience]]
