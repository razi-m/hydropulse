"""What a real provider would need before it could exist. Names only, never values.

This module reads no environment, file or credential. A caller passes the names of
the settings it knows to be present.
"""

from collections.abc import Iterable, Mapping

DELIVERY_IMPLEMENTED = False

SETTINGS = {
    "TWILIO_ACCOUNT_SID": "required",
    "TWILIO_AUTH_TOKEN": "required, secret",
    "TWILIO_WHATSAPP_FROM": "required, the sandbox sender",
    "PUBLIC_APP_URL": "optional; a link is added only for a public HTTPS address",
}

PRECONDITIONS = (
    "CT-09 agreed by both agents and approved by the user",
    "M3-01 tables, row-level security and the pipeline's narrow grants applied "
    "with separate authorization",
    "Watch verification record and criteria agreed (D-09)",
    "consent wording and version approved",
    "user authorization for notification delivery and the external service (D-13)",
    "recipients joined to the WhatsApp sandbox (S-04)",
)


def missing(present_names: Iterable[str]) -> list[str]:
    """Required setting names that weren't reported present."""
    if isinstance(present_names, (Mapping, str)):
        raise TypeError("pass setting names only, never values")
    present = set(present_names)
    return [name for name, kind in SETTINGS.items()
            if kind.startswith("required") and name not in present]
