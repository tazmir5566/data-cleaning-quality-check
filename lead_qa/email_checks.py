"""Offline email SYNTAX and DOMAIN-FORMAT checks.

What this does: checks that an address is well formed (a practical subset of
RFC 5321/5322), that its domain is well formed, and raises informational flags
(role-based, free-mail style, reserved test domain, domain differs from the
company website).

What this does NOT do: look up DNS/MX records, contact any mail server, or
confirm that a mailbox exists. A "valid" syntax result says nothing about
deliverability. Use a dedicated verification tool for that and record its
result through the enrichment workflow.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

LOCAL_RE = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$")
LABEL_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")

# RFC 2606 / RFC 6761 names that can never receive real mail.
RESERVED_TLDS = {"example", "test", "invalid", "localhost"}
RESERVED_DOMAINS = {"example.com", "example.net", "example.org"}

ROLE_LOCALS = {
    "info", "sales", "support", "admin", "contact", "hello", "office", "procurement",
    "billing", "accounts", "marketing", "hr", "jobs", "careers", "team", "enquiries",
    "inquiries", "help", "service", "noreply", "no-reply", "postmaster", "webmaster",
    "press", "media", "orders", "purchasing", "partners",
}
FREE_MAIL_LABELS = {
    "gmail", "googlemail", "yahoo", "ymail", "hotmail", "outlook", "live", "msn", "aol",
    "icloud", "proton", "protonmail", "gmx", "mail", "yandex", "qq", "163", "rediffmail",
}
SECOND_LEVEL_GENERIC = {"co", "com", "org", "net", "ac", "gov", "edu"}


@dataclass
class EmailCheck:
    address: str
    syntax: str  # valid | invalid | non_ascii | missing
    reason: str = ""
    domain: str = ""
    flags: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.syntax == "valid"


def domain_problem(domain: str) -> str:
    """Return '' if the domain is well formed, else a short reason code."""
    if not domain:
        return "domain_missing"
    if len(domain) > 253:
        return "domain_too_long"
    labels = domain.split(".")
    if len(labels) < 2:
        return "domain_missing_tld"
    for lab in labels:
        if not LABEL_RE.match(lab):
            return "domain_invalid_label"
    tld = labels[-1]
    if not (re.fullmatch(r"[a-z]{2,63}", tld) or re.fullmatch(r"xn--[a-z0-9-]{1,59}", tld)):
        return "tld_invalid"
    return ""


def is_reserved_domain(domain: str) -> bool:
    d = domain.lower()
    return d.rsplit(".", 1)[-1] in RESERVED_TLDS or d in RESERVED_DOMAINS or any(
        d.endswith("." + r) for r in RESERVED_DOMAINS)


def _free_mail_style(domain: str) -> bool:
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    sld = labels[-2]
    if sld in SECOND_LEVEL_GENERIC and len(labels) >= 3:
        sld = labels[-3]
    return sld in FREE_MAIL_LABELS


def _same_site(email_domain: str, website_domain: str) -> bool:
    return email_domain == website_domain or email_domain.endswith("." + website_domain)


def check_email(address: str | None, website_domain: str = "", synthetic: bool = False) -> EmailCheck:
    """Check one address. ``synthetic=True`` accepts reserved test domains
    (.example etc.) so demonstration data can be processed; real data should
    leave it False, which treats reserved domains as invalid."""
    raw = address or ""
    addr = raw.strip()
    if not addr:
        return EmailCheck(addr, "missing", "empty")
    if re.search(r"\s", addr):
        return EmailCheck(addr, "invalid", "contains_whitespace")
    if addr.count("@") == 0:
        return EmailCheck(addr, "invalid", "missing_at")
    if addr.count("@") > 1:
        return EmailCheck(addr, "invalid", "multiple_at")
    local, domain = addr.split("@")
    domain = domain.lower()
    if not local:
        return EmailCheck(addr, "invalid", "local_empty", domain)
    if not addr.isascii():
        return EmailCheck(addr, "non_ascii", "internationalised_address_not_checked", domain,
                          ["non_ascii_unchecked"])
    if len(addr) > 254:
        return EmailCheck(addr, "invalid", "address_too_long", domain)
    if len(local) > 64:
        return EmailCheck(addr, "invalid", "local_too_long", domain)
    if not LOCAL_RE.match(local):
        return EmailCheck(addr, "invalid", "local_invalid_chars", domain)
    problem = domain_problem(domain)
    if problem:
        return EmailCheck(addr, "invalid", problem, domain)

    flags: list[str] = []
    if is_reserved_domain(domain):
        if not synthetic:
            return EmailCheck(addr, "invalid", "reserved_domain", domain)
        flags.append("reserved_domain")
    if local.lower().split("+", 1)[0] in ROLE_LOCALS:
        flags.append("role_based")
    free = _free_mail_style(domain)
    if free:
        flags.append("free_mail_style")
    if website_domain and not free and not _same_site(domain, website_domain.lower()):
        flags.append("domain_differs_from_website")
    return EmailCheck(addr, "valid", "", domain, flags)
