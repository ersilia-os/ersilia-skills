"""Shared utilities for literature-digest fetchers and ranker.

Keep this module dependency-free: it uses the standard library only, so every script runs
under any Python (the default conda env has no `requests`).
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen


# Required fields per `references/source-catalogue.md`.
REQUIRED_ITEM_FIELDS = ("title", "authors", "venue", "date", "url", "source")


def warn(msg: str) -> None:
    """Log a warning to stderr; fetchers and the ranker call this on partial failure."""
    print(f"WARNING: {msg}", file=sys.stderr, flush=True)


def http_get_text(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> str:
    """GET a URL and return the decoded body, using only the standard library.

    Parameters
    ----------
    url : str
        Endpoint to fetch.
    params : dict, optional
        Query-string parameters, URL-encoded and appended to ``url``.
    headers : dict, optional
        Extra request headers.
    timeout : int
        Socket timeout in seconds.

    Returns
    -------
    str
        The response body.

    Raises
    ------
    OSError
        On network errors and non-2xx responses (``urllib.error.URLError`` and
        ``HTTPError`` both subclass it).
    """
    if params:
        url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
    req = Request(url, headers={"User-Agent": "ersilia-literature-digest/1.0", **(headers or {})})
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https endpoints
        return resp.read().decode("utf-8")


def http_get_json(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> Any:
    """GET a URL and decode the JSON body (see :func:`http_get_text`).

    Raises
    ------
    OSError
        On network errors and non-2xx responses.
    ValueError
        If the body is not valid JSON.
    """
    return json.loads(http_get_text(url, params, headers, timeout))


def parse_date(s: str) -> date:
    """Accept YYYY-MM-DD or YYYY/MM/DD and return a `date`."""
    s = s.strip().replace("/", "-")
    return datetime.strptime(s, "%Y-%m-%d").date()


def normalise_doi(raw: str | None) -> str | None:
    """Strip URL prefix, lowercase, no trailing punctuation. Return None for empty input."""
    if not raw:
        return None
    s = raw.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    s = s.rstrip(".,;)")
    return s or None


# Matches a DOI anywhere in a string. Conservative: requires the `10.` prefix and a slash.
# The match is greedy and stops only at whitespace, quotes, angle brackets, backticks, or a
# URL query/fragment. Trailing punctuation is stripped afterwards. (A lazy match that stops at
# the first "." truncates real DOIs such as 10.1021/acs.jmedchem.6c00791 to 10.1021/acs.)
DOI_REGEX = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>`?#]+)", re.IGNORECASE)

# A URL may hold balanced parentheses: Lancet and Cell Press article paths carry PIIs such as
# PIIS0140-6736(26)01234-5. A pattern that stopped at the first ")" truncated them, and every
# article in a table-of-contents email collapsed onto one prefix and was deduplicated away
# (2026-12-22: 26 Lancet papers became 1). An unbalanced closing ")" is still left out.
URL_REGEX = re.compile(r"https?://(?:[^\s()\"<>|\]]|\([^\s()\"<>|\]]*\))+")


def strip_unbalanced_tail(text: str) -> str:
    """Trim trailing punctuation from a URL or DOI match.

    A trailing ")" goes only when it has no "(" partner, so "(see https://x.org/a)" loses
    its closing bracket while "10.1016/S0140-6736(26)" keeps its own.
    """
    while text:
        unbalanced = text[-1] == ")" and text.count(")") > text.count("(")
        if text[-1] in ".,;:]}'\"" or unbalanced:
            text = text[:-1]
        else:
            break
    return text

# Publisher article URLs append page-id or slug segments after the DOI. Trim them.
_ACS_DOI = re.compile(r"^(10\.1021/[^/]+)/.+$")
_OUP_DOI = re.compile(r"^(10\.1093/[^/]+/[^/]+)/.+$")


def _trim_publisher_suffix(doi: str) -> str:
    """Cut URL path segments that publishers append after the DOI (ACS, OUP)."""
    for pattern in (_ACS_DOI, _OUP_DOI):
        m = pattern.match(doi)
        if m:
            return m.group(1)
    return doi


def extract_dois(text: str) -> list[str]:
    """All DOIs found in `text`, normalised and deduplicated."""
    seen: set[str] = set()
    out: list[str] = []
    for match in DOI_REGEX.findall(text or ""):
        d = normalise_doi(strip_unbalanced_tail(match))
        d = _trim_publisher_suffix(d) if d else d
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


# arXiv IDs: new format (2403.12345 or 2403.12345v2) or old format (q-bio.BM/0501001).
ARXIV_REGEX = re.compile(
    r"\b(?:arXiv:)?(?P<id>(\d{4}\.\d{4,5})(v\d+)?|[a-z\-]+(?:\.[A-Z]{2})?/\d{7}(v\d+)?)\b",
    re.IGNORECASE,
)


def extract_arxiv_ids(text: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for m in ARXIV_REGEX.finditer(text or ""):
        aid = m.group("id").lower()
        # Strip version suffix for canonical matching.
        aid = re.sub(r"v\d+$", "", aid)
        if aid not in seen:
            seen.add(aid)
            out.append(aid)
    return out


def normalise_url(url: str | None) -> str | None:
    """Lowercase scheme/host, drop fragment + tracking query params."""
    if not url:
        return None
    try:
        p = urlparse(url.strip())
    except ValueError:
        return None
    if not p.scheme or not p.netloc:
        return None
    drop_params = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"}
    query = "&".join(
        kv for kv in (p.query or "").split("&")
        if kv and kv.split("=", 1)[0] not in drop_params
    )
    return urlunparse((p.scheme.lower(), p.netloc.lower(), p.path, p.params, query, ""))


def normalise_title(title: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace. Used for fuzzy dedup."""
    if not title:
        return ""
    s = re.sub(r"[\s ]+", " ", title.lower())
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return s.strip()


def title_similarity(a: str, b: str) -> float:
    """Bag-of-words Jaccard over normalised titles. Good enough for dedup at 0.92 threshold."""
    ta = set(normalise_title(a).split())
    tb = set(normalise_title(b).split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def validate_item(item: dict[str, Any]) -> list[str]:
    """Return a list of validation errors. Empty list means the item is well-formed."""
    errs: list[str] = []
    for field in REQUIRED_ITEM_FIELDS:
        if field not in item or item[field] in (None, "", []):
            errs.append(f"missing or empty required field: {field}")
    if "authors" in item and not isinstance(item["authors"], list):
        errs.append("authors must be a list")
    elif "authors" in item:
        for i, a in enumerate(item["authors"]):
            if not isinstance(a, dict) or not a.get("name"):
                errs.append(f"authors[{i}] missing name")
    if "date" in item and item["date"]:
        try:
            parse_date(item["date"])
        except ValueError:
            errs.append(f"date not YYYY-MM-DD: {item['date']!r}")
    return errs


def write_json(path: str, items: Iterable[dict[str, Any]]) -> None:
    """Write a JSON array of items to `path`, creating parent dirs as needed."""
    items_list = list(items)
    p = Path(path).expanduser().resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(items_list, f, indent=2, ensure_ascii=False)


def read_json(path: str) -> list[dict[str, Any]]:
    """Read a JSON array of items. Returns `[]` if the file is missing or empty."""
    p = Path(path).expanduser().resolve()
    if not p.exists() or p.stat().st_size == 0:
        return []
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path}: expected a JSON list, got {type(data).__name__}")
    return data
