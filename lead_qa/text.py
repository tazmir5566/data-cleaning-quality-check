"""Text normalisation helpers. Every function is pure and deterministic."""

from __future__ import annotations

import re

SMALL_WORDS = {"of", "and", "the", "for", "in", "at", "to", "a", "an", "on", "or"}

US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "district of columbia": "DC", "florida": "FL", "georgia": "GA", "hawaii": "HI",
    "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI",
    "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}
US_STATE_CODES = set(US_STATES.values())

COUNTRY_SYNONYMS = {
    "usa": "United States", "us": "United States", "u.s.": "United States",
    "u.s.a.": "United States", "u.s.a": "United States",
    "united states": "United States", "united states of america": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "united kingdom": "United Kingdom",
}


def collapse(value: str | None) -> str:
    """Trim and collapse runs of whitespace to single spaces."""
    return re.sub(r"\s+", " ", value or "").strip()


def _cap_first_alpha(segment: str) -> str:
    for i, ch in enumerate(segment):
        if ch.isalpha():
            return segment[:i] + ch.upper() + segment[i + 1:].lower()
    return segment


def _cap_segments(token: str) -> str:
    """Capitalise each hyphen/apostrophe-separated part: o'neill -> O'Neill."""
    parts = re.split(r"([-'’])", token)
    return "".join(_cap_first_alpha(p) if i % 2 == 0 else p for i, p in enumerate(parts))


def _is_single_case(token: str) -> bool:
    return token.islower() or token.isupper()


def title_name(value: str) -> str:
    """Fix names written all lower or all upper. Mixed-case names are left alone
    (McDonald stays McDonald). Known limit: all-lower 'mcdonald' becomes 'Mcdonald'."""
    out = []
    for tok in collapse(value).split(" "):
        out.append(_cap_segments(tok) if tok and _is_single_case(tok) else tok)
    return " ".join(out)


def title_job(value: str) -> str:
    """Fix job titles written all lower or all upper. Short all-caps tokens
    (VP, CTO, CEO) are treated as acronyms and kept. Mixed-case tokens are kept."""
    tokens = collapse(value).split(" ")
    out = []
    for i, tok in enumerate(tokens):
        letters = [c for c in tok if c.isalpha()]
        if not tok or not letters:
            out.append(tok)
        elif tok.isupper() and len(letters) <= 4:
            out.append(tok)
        elif tok.lower().strip(",.;:") in SMALL_WORDS and tok.islower() and i > 0:
            out.append(tok)
        elif _is_single_case(tok):
            out.append(_cap_segments(tok))
        else:
            out.append(tok)
    return " ".join(out)


def clean_company(value: str) -> str:
    """Trim; title-case if all lower/upper; drop commas and token-final periods
    (``Acme Analytics, Inc.`` -> ``Acme Analytics Inc``)."""
    s = collapse(value)
    if not s:
        return ""
    if _is_single_case(s):
        s = " ".join(_cap_first_alpha(t) if t.isalpha() or t[:1].isalpha() else t
                     for t in s.split(" "))
    s = s.replace(",", "")
    s = " ".join(t[:-1] if t.endswith(".") and len(t) > 1 else t for t in s.split(" "))
    return collapse(s)


def title_city(value: str) -> str:
    s = collapse(value)
    if s and _is_single_case(s):
        return " ".join(_cap_segments(t) for t in s.split(" "))
    return s


def clean_website(value: str) -> str:
    """Lowercase bare domain: no protocol, www., path, query or fragment."""
    s = collapse(value).lower()
    s = re.sub(r"^[a-z][a-z0-9+.\-]*://", "", s)
    s = re.split(r"[/?#]", s, maxsplit=1)[0]
    s = re.sub(r"^www\.", "", s)
    return s.rstrip(".")


def normalise_state(value: str) -> str:
    """Full US state name or code in any case -> two-letter code. Unknown values
    are returned trimmed and unchanged (never guessed)."""
    s = collapse(value)
    if not s:
        return ""
    if s.lower() in US_STATES:
        return US_STATES[s.lower()]
    if s.upper() in US_STATE_CODES:
        return s.upper()
    return s


def normalise_country(value: str) -> str:
    s = collapse(value)
    if not s:
        return ""
    mapped = COUNTRY_SYNONYMS.get(s.lower())
    if mapped:
        return mapped
    if _is_single_case(s) and len(s) > 3:
        return " ".join(_cap_first_alpha(t) for t in s.split(" "))
    return s


def split_city_state(city: str, state: str) -> tuple[str, str, bool]:
    """'Austin, TX' with an empty state field -> ('Austin', 'TX', True)."""
    if state.strip() or "," not in city:
        return city, state, False
    left, right = city.rsplit(",", 1)
    if left.strip() and right.strip():
        return collapse(left), collapse(right), True
    return city, state, False


def company_key(value: str) -> str:
    """Comparison key only (never written to output)."""
    return re.sub(r"[^a-z0-9]", "", value.lower())
