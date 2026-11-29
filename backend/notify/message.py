"""Self-contained alert text (TRD section 5.6 step 5). Draft wording, not approved."""

import ipaddress
from urllib.parse import urlsplit

from .eligibility import Candidate

TRIGGERS = {"observed": "measured decline", "forecast": "forecast decline",
            "both": "measured and forecast decline"}


def public_link(url: str | None) -> str | None:
    """The link to include: HTTPS and not an address that only works locally."""
    if not url:
        return None
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or parts.username or "." not in host \
            or host.endswith((".local", ".localhost", ".internal")):
        return None
    try:
        if not ipaddress.ip_address(host).is_global:
            return None
    except ValueError:
        pass  # a host name
    return url


def render(candidate: Candidate, area_name: str, app_url: str | None = None) -> str:
    warning = candidate.warning
    lines = [f"HydroPulse Watch: {area_name}",
             f"Reason: unusual {TRIGGERS[warning['trigger']]} in groundwater level "
             "at the monitoring station.",
             f"Evidence quality at issue: {warning.get('evidence_band') or 'not scored'}.",
             f"Latest reading used: {warning['measurement_day']}.",
             f"Suggested action: {warning['action_text']}",
             "This describes one station, not your borewell."]
    link = public_link(app_url)
    if link:
        lines.append(link)
    return "\n".join(lines)
