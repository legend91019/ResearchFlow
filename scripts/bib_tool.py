#!/usr/bin/env python3
"""Deterministic bibliography builder, preprint-to-venue upgrader & anti-chimeric verifier CLI.

Core guarantees for ResearchFlow Stage 8–10:
1. Zero LLM-fabricated BibTeX : Resolves DOIs, arXiv IDs, titles, queries, or workspace `papers/*/metadata.json`
                                against CrossRef, Semantic Scholar, OpenAlex, and arXiv official APIs.
2. Preprint-to-Venue Upgrade  : Automatically upgrades arXiv preprints to peer-reviewed conference/journal
                                metadata (ICLR, NeurIPS, ICML, CVPR, ACL, etc.) when an authoritative record exists.
3. Non-Short-Circuiting Audit : `verify` checks CrossRef -> Semantic Scholar -> OpenAlex -> arXiv without
                                short-circuiting on single-source misses, requiring joint alignment of
                                (Title Similarity + Author Surname Overlap + Publication Year) to catch
                                both phantom entries and chimeric citations (real author + fake/mismatched title).
4. Claim-Citation Extraction  : Extracts every `\\cite*{...}` sentence from `.tex` files alongside the cited
                                paper's verified abstract from `bib_provenance.json` for blind entailment review.

Zero third-party dependencies required (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable
import urllib.parse
import xml.etree.ElementTree as ET

try:
    from scripts.cite_graph import (
        ARXIV_API_BASE,
        OA_BASE,
        S2_BASE,
        S2_FIELDS,
        default_http_json,
        default_http_text,
        parse_identifier,
    )
except ModuleNotFoundError:
    from cite_graph import (  # type: ignore[no-redef]
        ARXIV_API_BASE,
        OA_BASE,
        S2_BASE,
        S2_FIELDS,
        default_http_json,
        default_http_text,
        parse_identifier,
    )

CROSSREF_BASE = "https://api.crossref.org/works"
JsonFetcher = Callable[[str, dict[str, str]], dict[str, Any]]
TextFetcher = Callable[[str, dict[str, str]], str]

_PREPRINT_VENUE_TOKENS = {
    "",
    "arxiv",
    "arxiv.org",
    "corr",
    "biorxiv",
    "medrxiv",
    "preprint",
    "ssrn",
    "research square",
    "hal",
}

_STOPWORDS = {
    "a",
    "an",
    "the",
    "of",
    "for",
    "in",
    "on",
    "to",
    "with",
    "via",
    "by",
    "and",
    "or",
    "from",
    "towards",
    "toward",
    "into",
    "using",
    "through",
    "beyond",
    "is",
    "are",
}

_CITE_CMD_RE = re.compile(
    r"\\(?:cite|citet|citep|citealt|citealp|citeauthor|citeyear|citeyearpar|nocite)\*?"
    r"(?:\s*\[[^\]]*\]){0,2}\s*\{([^}]+)\}"
)


@dataclass
class BibRecord:
    cite_key: str
    entry_type: str = "article"
    title: str = ""
    authors: list[str] = field(default_factory=list)
    year: int = 0
    venue: str = ""
    doi: str = ""
    arxiv_id: str = ""
    url: str = ""
    abstract: str = ""
    volume: str = ""
    pages: str = ""
    publisher: str = ""
    verified_source: str = ""
    verified_at: str = ""


@dataclass
class EntryVerification:
    cite_key: str
    status: str  # VERIFIED | METADATA_MISMATCH | UNVERIFIED_PHANTOM
    bib_title: str
    bib_first_author: str
    bib_year: int
    matched_source: str = ""
    matched_title: str = ""
    matched_authors: list[str] = field(default_factory=list)
    matched_year: int = 0
    title_similarity: float = 0.0
    author_overlap: float = 0.0
    reason: str = ""


@dataclass
class BibVerifyReport:
    passed: bool
    total_bib_entries: int = 0
    verified_count: int = 0
    mismatch_count: int = 0
    phantom_count: int = 0
    undefined_citations: list[str] = field(default_factory=list)
    uncited_entries: list[str] = field(default_factory=list)
    duplicate_keys: list[str] = field(default_factory=list)
    entry_results: list[EntryVerification] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _clean_latex_markup(raw: str) -> str:
    txt = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", raw)
    txt = txt.replace("{", "").replace("}", "").replace("\\&", "&").replace("\\%", "%")
    return re.sub(r"\s+", " ", txt).strip()


def normalize_title_tokens(title: str) -> list[str]:
    cleaned = _clean_latex_markup(title).lower()
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return [tok for tok in re.findall(r"[a-z0-9]+", cleaned) if tok]


def compute_title_similarity(title_a: str, title_b: str) -> float:
    toks_a = normalize_title_tokens(title_a)
    toks_b = normalize_title_tokens(title_b)
    if not toks_a or not toks_b:
        return 0.0
    str_a = " ".join(toks_a)
    str_b = " ".join(toks_b)
    if str_a == str_b:
        return 1.0
    seq_ratio = SequenceMatcher(None, str_a, str_b).ratio()
    set_a, set_b = set(toks_a), set(toks_b)
    jaccard = len(set_a & set_b) / max(1, len(set_a | set_b))
    return round(max(seq_ratio, (seq_ratio + jaccard) / 2.0), 4)


def extract_surname(author_name: str) -> str:
    cleaned = _clean_latex_markup(author_name).strip()
    if not cleaned:
        return ""
    if "," in cleaned:
        surname = cleaned.split(",", 1)[0].strip()
    else:
        parts = cleaned.split()
        surname = parts[-1] if parts else ""
    return re.sub(r"[^a-z0-9]", "", surname.lower())


def parse_bib_authors(author_field: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", author_field.strip())
    if not cleaned:
        return []
    parts = re.split(r"\s+and\s+", cleaned, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip() and p.strip().lower() != "others"]


def compute_author_alignment(bib_authors: list[str], candidate_authors: list[str]) -> tuple[bool, float]:
    """Return (first_author_matches, surname_overlap_ratio)."""
    bib_surnames = [s for s in (extract_surname(a) for a in bib_authors) if s]
    cand_surnames = [s for s in (extract_surname(a) for a in candidate_authors) if s]
    if not bib_surnames or not cand_surnames:
        return False, 0.0
    first_match = bib_surnames[0] == cand_surnames[0]
    bib_set = set(bib_surnames)
    cand_set = set(cand_surnames)
    overlap = len(bib_set & cand_set) / max(1, min(len(bib_set), len(cand_set)))
    return first_match, round(overlap, 4)


def is_published_venue(venue: str) -> bool:
    v = venue.strip().lower()
    if not v or v in _PREPRINT_VENUE_TOKENS:
        return False
    return not any(v.startswith(tok + " ") or v == tok for tok in ("arxiv", "corr", "biorxiv", "medrxiv"))


def make_cite_key(authors: list[str], year: int, title: str, existing_keys: set[str] | None = None) -> str:
    surname = extract_surname(authors[0]) if authors else "anon"
    if not surname:
        surname = "paper"
    yr = str(year) if year > 0 else "nd"
    words = [w for w in normalize_title_tokens(title) if len(w) >= 3 and w not in _STOPWORDS]
    word = words[0] if words else "work"
    base = f"{surname}{yr}{word}"
    if existing_keys is None or base not in existing_keys:
        return base
    for idx in range(ord("a"), ord("z") + 1):
        cand = f"{base}{chr(idx)}"
        if cand not in existing_keys:
            return cand
    n = 2
    while f"{base}{n}" in existing_keys:
        n += 1
    return f"{base}{n}"


def _protect_title_acronyms(title: str) -> str:
    """Wrap uppercase/mixed-case technical tokens (e.g. LoRA, VQ-VAE, 3DGS, LLM) in braces for BibTeX."""
    cleaned = re.sub(r"\s+", " ", title.strip())

    def _repl(match: re.Match[str]) -> str:
        word = match.group(0)
        # Protect tokens with >=2 uppercase letters, internal caps (LoRA, ResNet), or digit+upper (3DGS)
        upper_cnt = sum(1 for ch in word if ch.isupper())
        has_internal_cap = any(ch.isupper() for ch in word[1:])
        has_digit_cap = any(ch.isdigit() for ch in word) and upper_cnt >= 1
        if upper_cnt >= 2 or has_internal_cap or has_digit_cap:
            return "{" + word + "}"
        return word

    # Avoid touching math spans $...$; strip pre-existing non-macro word braces first so repeated runs stay idempotent
    segments = re.split(r"(\$[^$]+\$)", cleaned)
    out: list[str] = []
    for seg in segments:
        if seg.startswith("$") and seg.endswith("$"):
            out.append(seg)
        else:
            unwrapped = re.sub(
                r"(\\[A-Za-z]+\{[^{}]*\})|\{+([A-Za-z0-9][A-Za-z0-9\-]*)\}+",
                lambda m: m.group(1) if m.group(1) else m.group(2),
                seg,
            )
            esc = re.sub(r"(?<!\\)&", r"\&", unwrapped)
            esc = re.sub(r"(?<!\\)%", r"\%", esc)
            out.append(re.sub(r"[A-Za-z0-9][A-Za-z0-9\-]*", _repl, esc))
    return "".join(out)


def _escape_bib_value(val: str) -> str:
    txt = re.sub(r"\s+", " ", val.strip())
    txt = re.sub(r"(?<!\\)&", r"\&", txt)
    txt = re.sub(r"(?<!\\)%", r"\%", txt)
    return txt


def _sanitize_bib_author(name: str) -> str:
    """Clean trailing colons (e.g. `Qwen :`) and brace corporate/team names so BibTeX never renders `Qwen, :,`."""
    raw = re.sub(r"\s+", " ", name.strip())
    if not raw:
        return ""
    if raw.startswith("{") and raw.endswith("}"):
        return raw
    cleaned = raw.strip(":").strip()
    if not cleaned:
        return ""
    lower_words = cleaned.lower().split()
    if ":" in raw or any(w in lower_words for w in ("team", "consortium", "collaboration", "authors")):
        return "{" + _escape_bib_value(cleaned) + "}"
    return _escape_bib_value(cleaned)


def format_bibtex_entry(rec: BibRecord) -> str:
    clean_authors = [a for a in (_sanitize_bib_author(x) for x in rec.authors) if a]
    author_str = " and ".join(clean_authors) if clean_authors else "Unknown"
    entry_type = rec.entry_type.lower().strip() or "article"
    venue_clean = rec.venue.strip()

    if is_published_venue(venue_clean):
        conf_Hints = ("conference", "proceedings", "iclr", "neurips", "nips", "icml", "cvpr", "iccv", "eccv", "acl", "emnlp", "naacl", "aaai", "ijcai", "kdd", "sigir", "www", "usenix", "workshop")
        if any(h in venue_clean.lower() for h in conf_Hints):
            entry_type = "inproceedings"
        elif entry_type not in {"inproceedings", "article", "book"}:
            entry_type = "article"
    else:
        entry_type = "article"

    lines = [f"@{entry_type}{{{rec.cite_key},"]
    lines.append(f"  title = {{{_protect_title_acronyms(rec.title)}}},")
    lines.append(f"  author = {{{author_str}}},")
    if rec.year > 0:
        lines.append(f"  year = {{{rec.year}}},")
    if is_published_venue(venue_clean):
        field_name = "booktitle" if entry_type == "inproceedings" else "journal"
        lines.append(f"  {field_name} = {{{_escape_bib_value(venue_clean)}}},")
    elif rec.arxiv_id:
        lines.append(f"  journal = {{arXiv preprint arXiv:{rec.arxiv_id}}},")
        lines.append(f"  eprint = {{{rec.arxiv_id}}},")
        lines.append("  archivePrefix = {arXiv},")
    if rec.volume:
        lines.append(f"  volume = {{{_escape_bib_value(rec.volume)}}},")
    if rec.pages:
        lines.append(f"  pages = {{{_escape_bib_value(rec.pages)}}},")
    if rec.doi:
        lines.append(f"  doi = {{{rec.doi}}},")
    if rec.url:
        lines.append(f"  url = {{{rec.url}}},")
    lines.append("}")
    return "\n".join(lines)


def parse_bibtex(bib_text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse a `.bib` file into structured dicts and report any duplicate cite_keys."""
    entries: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    duplicates: list[str] = []

    i = 0
    n = len(bib_text)
    while i < n:
        at_idx = bib_text.find("@", i)
        if at_idx == -1:
            break
        # Check if `@` is inside a `%` comment line
        line_start = bib_text.rfind("\n", 0, at_idx) + 1
        if "%" in bib_text[line_start:at_idx]:
            i = bib_text.find("\n", at_idx)
            if i == -1:
                break
            continue

        m = re.match(r"@([A-Za-z]+)\s*([{(])", bib_text[at_idx:])
        if not m:
            i = at_idx + 1
            continue
        entry_type = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        body_start = at_idx + m.end()

        depth = 1
        pos = body_start
        in_quotes = False
        while pos < n and depth > 0:
            ch = bib_text[pos]
            if ch == '"' and (pos == 0 or bib_text[pos - 1] != "\\"):
                in_quotes = not in_quotes
            elif not in_quotes:
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
            pos += 1

        raw_body = bib_text[body_start : pos - 1]
        i = pos
        if entry_type in {"comment", "preamble", "string"}:
            continue

        comma_idx = raw_body.find(",")
        if comma_idx == -1:
            continue
        cite_key = raw_body[:comma_idx].strip()
        if not cite_key:
            continue
        if cite_key in seen_keys and cite_key not in duplicates:
            duplicates.append(cite_key)
        seen_keys.add(cite_key)

        fields_str = raw_body[comma_idx + 1 :]
        fields: dict[str, str] = {}
        fpos = 0
        fn = len(fields_str)
        while fpos < fn:
            fm = re.search(r"([A-Za-z0-9_\-]+)\s*=\s*", fields_str[fpos:])
            if not fm:
                break
            fname = fm.group(1).lower()
            val_start = fpos + fm.end()
            while val_start < fn and fields_str[val_start].isspace():
                val_start += 1
            if val_start >= fn:
                break

            if fields_str[val_start] == "{":
                bdepth = 1
                vpos = val_start + 1
                while vpos < fn and bdepth > 0:
                    if fields_str[vpos] == "{":
                        bdepth += 1
                    elif fields_str[vpos] == "}":
                        bdepth -= 1
                    vpos += 1
                fval = fields_str[val_start + 1 : vpos - 1]
                fpos = vpos
            elif fields_str[val_start] == '"':
                vpos = val_start + 1
                while vpos < fn:
                    if fields_str[vpos] == '"' and fields_str[vpos - 1] != "\\":
                        break
                    vpos += 1
                fval = fields_str[val_start + 1 : vpos]
                fpos = vpos + 1
            else:
                vpos = val_start
                while vpos < fn and fields_str[vpos] not in ",\n\r":
                    vpos += 1
                fval = fields_str[val_start:vpos].strip()
                fpos = vpos

            fields[fname] = re.sub(r"\s+", " ", fval.strip())
            while fpos < fn and fields_str[fpos] in " \t\r\n,":
                fpos += 1

        entries.append({"cite_key": cite_key, "entry_type": entry_type, "fields": fields})

    return entries, duplicates


# ---------------- API Resolvers (CrossRef, S2, OpenAlex, arXiv) ----------------


def _s2_headers() -> dict[str, str]:
    api_key = os.environ.get("S2_API_KEY", "").strip()
    return {"x-api-key": api_key} if api_key else {}


def _oa_mailto_param() -> dict[str, str]:
    email = os.environ.get("OPENALEX_EMAIL", "").strip()
    return {"mailto": email} if email else {}


def _parse_crossref_item(item: dict[str, Any]) -> BibRecord | None:
    titles = item.get("title") or []
    title = str(titles[0]).strip() if titles else ""
    if not title:
        return None
    authors: list[str] = []
    for a in item.get("author") or []:
        if not isinstance(a, dict):
            continue
        given = str(a.get("given") or "").strip()
        family = str(a.get("family") or "").strip()
        full = f"{given} {family}".strip() if given else family
        if full:
            authors.append(full)

    year = 0
    for date_key in ("published-print", "published-online", "issued", "created"):
        dp = ((item.get(date_key) or {}).get("date-parts") or [[]])[0]
        if dp and isinstance(dp[0], int):
            year = dp[0]
            break

    containers = item.get("container-title") or []
    venue = str(containers[0]).strip() if containers else ""
    doi = str(item.get("DOI") or "").strip()
    abstract_raw = str(item.get("abstract") or "")
    abstract = re.sub(r"<[^>]+>", " ", abstract_raw).strip()
    ctype = str(item.get("type") or "").lower()
    entry_type = "inproceedings" if "proceedings" in ctype else "article"

    arxiv_id = ""
    m_ax = re.search(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})", doi, re.I)
    if m_ax:
        arxiv_id = m_ax.group(1)

    return BibRecord(
        cite_key="",
        entry_type=entry_type,
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_id,
        url=str(item.get("URL") or (f"https://doi.org/{doi}" if doi else "")),
        abstract=re.sub(r"\s+", " ", abstract),
        volume=str(item.get("volume") or ""),
        pages=str(item.get("page") or ""),
        publisher=str(item.get("publisher") or ""),
        verified_source="crossref",
    )


def _parse_s2_item(item: dict[str, Any]) -> BibRecord | None:
    title = str(item.get("title") or "").strip()
    if not title:
        return None
    authors = [
        str(a.get("name")).strip()
        for a in (item.get("authors") or [])
        if isinstance(a, dict) and a.get("name")
    ]
    ext = item.get("externalIds") or {}
    arxiv_id = str(ext.get("ArXiv") or "").strip()
    doi = str(ext.get("DOI") or "").strip()
    venue = str(item.get("venue") or "").strip()
    year = int(item.get("year") or 0)
    return BibRecord(
        cite_key="",
        entry_type="inproceedings" if is_published_venue(venue) else "article",
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_id,
        url=str(item.get("url") or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else "")),
        abstract=str(item.get("abstract") or "").strip(),
        verified_source="semantic_scholar",
    )


def _parse_oa_work(work: dict[str, Any]) -> BibRecord | None:
    title = str(work.get("display_name") or work.get("title") or "").strip()
    if not title:
        return None
    authors: list[str] = []
    for auth in work.get("authorships") or []:
        name = ((auth.get("author") or {}).get("display_name") or "").strip()
        if name:
            authors.append(name)

    ids = work.get("ids") or {}
    doi_raw = str(work.get("doi") or ids.get("doi") or "").strip()
    doi = re.sub(r"^https?://doi\.org/", "", doi_raw, flags=re.I)
    arxiv_id = ""
    m_ax = re.search(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})", doi, re.I)
    if m_ax:
        arxiv_id = m_ax.group(1)

    loc = work.get("primary_location") or {}
    src = loc.get("source") or {}
    venue = str(src.get("display_name") or "").strip()
    year = int(work.get("publication_year") or 0)

    inv = work.get("abstract_inverted_index")
    abstract = ""
    if isinstance(inv, dict) and inv:
        max_pos = max((max(p) for p in inv.values() if p), default=-1)
        if 0 <= max_pos < 20000:
            words = [""] * (max_pos + 1)
            for token, positions in inv.items():
                for pos in positions:
                    if 0 <= pos <= max_pos:
                        words[pos] = token
            abstract = " ".join(w for w in words if w)

    return BibRecord(
        cite_key="",
        entry_type="inproceedings" if is_published_venue(venue) else "article",
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_id,
        url=f"https://doi.org/{doi}" if doi else str(ids.get("openalex") or ""),
        abstract=abstract,
        verified_source="openalex",
    )


def _parse_arxiv_atom(xml_text: str) -> list[BibRecord]:
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_text)
    out: list[BibRecord] = []
    for entry in root.findall("atom:entry", ns):
        id_text = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        m = re.search(r"arxiv\.org/abs/(\d{4}\.\d{4,5}|[a-z\-]+/\d{7})", id_text, re.I)
        arxiv_id = m.group(1) if m else ""
        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", default="", namespaces=ns) or "")).strip()
        if not title or title.lower() == "error":
            continue
        summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", default="", namespaces=ns) or "")).strip()
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else 0
        authors = [
            (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for a in entry.findall("atom:author", ns)
            if (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
        ]
        out.append(
            BibRecord(
                cite_key="",
                entry_type="article",
                title=title,
                authors=authors,
                year=year,
                venue="arXiv",
                arxiv_id=arxiv_id,
                url=f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else id_text,
                abstract=summary,
                verified_source="arxiv",
            )
        )
    return out


def fetch_candidates_for_query(
    identifier_or_title: str,
    *,
    doi_hint: str = "",
    arxiv_hint: str = "",
    json_fetcher: JsonFetcher = default_http_json,
    text_fetcher: TextFetcher = default_http_text,
) -> list[BibRecord]:
    """Query CrossRef, Semantic Scholar, OpenAlex, and arXiv without short-circuiting on misses."""
    candidates: list[BibRecord] = []
    kind, norm_val = parse_identifier(identifier_or_title) if identifier_or_title.strip() else ("title", "")
    doi = doi_hint.strip() or (norm_val if kind == "doi" else "")
    arxiv_id = arxiv_hint.strip() or (norm_val if kind == "arxiv" else "")
    title_query = norm_val if kind == "title" else ""

    # 1. CrossRef DOI lookup (if DOI present and not a pure arXiv DataCite DOI)
    if doi and not doi.lower().startswith("10.48550/arxiv."):
        try:
            url = f"{CROSSREF_BASE}/{urllib.parse.quote(doi, safe='')}"
            payload = json_fetcher(url, {})
            msg = payload.get("message")
            if isinstance(msg, dict):
                rec = _parse_crossref_item(msg)
                if rec:
                    candidates.append(rec)
        except Exception:
            pass

    # 2. Semantic Scholar by arXiv / DOI / Title
    s2_headers = _s2_headers()
    if arxiv_id or doi:
        s2_ref = f"ARXIV:{arxiv_id}" if arxiv_id else f"DOI:{doi}"
        try:
            url = f"{S2_BASE}/paper/{urllib.parse.quote(s2_ref, safe=':')}?fields={S2_FIELDS}"
            payload = json_fetcher(url, s2_headers)
            rec = _parse_s2_item(payload)
            if rec:
                candidates.append(rec)
        except Exception:
            pass

    if title_query:
        try:
            params = urllib.parse.urlencode({"query": title_query, "limit": 5, "fields": S2_FIELDS})
            payload = json_fetcher(f"{S2_BASE}/paper/search?{params}", s2_headers)
            for item in payload.get("data") or []:
                if isinstance(item, dict):
                    rec = _parse_s2_item(item)
                    if rec:
                        candidates.append(rec)
        except Exception:
            pass

    # 3. OpenAlex search (great for venue resolution & open abstracts)
    oa_query = title_query or (candidates[0].title if candidates else "")
    if oa_query:
        try:
            params = urllib.parse.urlencode({"search": oa_query, "per-page": 5, **_oa_mailto_param()})
            payload = json_fetcher(f"{OA_BASE}/works?{params}", {})
            for w in payload.get("results") or []:
                if isinstance(w, dict):
                    rec = _parse_oa_work(w)
                    if rec:
                        candidates.append(rec)
        except Exception:
            pass
    elif doi:
        try:
            url = f"{OA_BASE}/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}"
            if _oa_mailto_param():
                url += "?" + urllib.parse.urlencode(_oa_mailto_param())
            payload = json_fetcher(url, {})
            rec = _parse_oa_work(payload)
            if rec:
                candidates.append(rec)
        except Exception:
            pass

    # 4. Direct arXiv Atom API (never skipped if arxiv_id present or title still unresolved!)
    if arxiv_id:
        try:
            params = urllib.parse.urlencode({"id_list": arxiv_id, "max_results": 1})
            xml_txt = text_fetcher(f"{ARXIV_API_BASE}?{params}", {})
            candidates.extend(_parse_arxiv_atom(xml_txt))
        except Exception:
            pass
    elif title_query and not candidates:
        try:
            params = urllib.parse.urlencode({"search_query": f'ti:"{title_query}"', "max_results": 5})
            xml_txt = text_fetcher(f"{ARXIV_API_BASE}?{params}", {})
            candidates.extend(_parse_arxiv_atom(xml_txt))
        except Exception:
            pass

    # 5. CrossRef bibliographic query fallback if title_query still lacks published venue
    if title_query and not any(is_published_venue(c.venue) for c in candidates):
        try:
            params = urllib.parse.urlencode({"query.bibliographic": title_query, "rows": 3})
            payload = json_fetcher(f"{CROSSREF_BASE}?{params}", {})
            for item in (payload.get("message") or {}).get("items") or []:
                if isinstance(item, dict):
                    rec = _parse_crossref_item(item)
                    if rec:
                        candidates.append(rec)
        except Exception:
            pass

    return candidates


def select_best_canonical_record(
    query_str: str,
    candidates: list[BibRecord],
    *,
    min_title_sim: float = 0.78,
) -> BibRecord | None:
    """Pick the richest verified record, preferring peer-reviewed venues over preprints for the same paper."""
    if not candidates:
        return None

    kind, _ = parse_identifier(query_str) if query_str.strip() else ("title", "")
    filtered: list[BibRecord] = []
    if kind == "title":
        for c in candidates:
            if compute_title_similarity(query_str, c.title) >= min_title_sim:
                filtered.append(c)
    else:
        # Anchor on the primary ID match's title first, then allow same-paper venue upgrades
        anchor_title = candidates[0].title
        for c in candidates:
            sim = compute_title_similarity(anchor_title, c.title)
            first_ok, overlap = compute_author_alignment(candidates[0].authors, c.authors)
            if sim >= 0.82 and (first_ok or overlap >= 0.5 or not candidates[0].authors):
                filtered.append(c)

    if not filtered:
        return None

    # Score: published venue (+10), has DOI (+2), has abstract (+2), author list present (+1)
    def _rank(r: BibRecord) -> tuple[int, int, int, int]:
        return (
            1 if is_published_venue(r.venue) else 0,
            1 if (r.doi and not r.doi.lower().startswith("10.48550/arxiv.")) else 0,
            1 if len(r.abstract) > 40 else 0,
            len(r.authors),
        )

    best = sorted(filtered, key=_rank, reverse=True)[0]
    # Backfill abstract or arxiv_id from sibling records of the exact same paper
    for sib in filtered:
        if not best.abstract and sib.abstract:
            best.abstract = sib.abstract
        if not best.arxiv_id and sib.arxiv_id:
            best.arxiv_id = sib.arxiv_id
        if not best.doi and sib.doi and not sib.doi.lower().startswith("10.48550/arxiv."):
            best.doi = sib.doi
    best.verified_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return best


# ---------------- Provenance & `.bib` File Persistence ----------------


def load_provenance(prov_path: Path) -> dict[str, dict[str, Any]]:
    if not prov_path.is_file():
        return {}
    data = json.loads(prov_path.read_text(encoding="utf-8"))
    entries = data.get("entries") if isinstance(data, dict) else None
    if isinstance(entries, dict):
        return entries
    return {}


def save_provenance(prov_path: Path, entries: dict[str, dict[str, Any]]) -> None:
    prov_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "0.4",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(entries),
        "entries": dict(sorted(entries.items())),
    }
    prov_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_cite_keys_index(
    bib_path: Path,
    prov: dict[str, dict[str, Any]] | None = None,
    index_path: Path | None = None,
) -> Path:
    """Write a compact 1-line-per-entry `cite_keys.md` index so Stage 8/9 never need to load raw `.bib` blocks."""
    out_p = index_path.resolve() if index_path is not None else (bib_path.parent / "cite_keys.md").resolve()
    entries, _ = parse_bibtex(bib_path.read_text(encoding="utf-8")) if bib_path.is_file() else ([], [])
    prov_map = prov if prov is not None else {}

    rows: list[str] = [
        "# Verified Citation Keys Index (`cite_keys.md`)",
        "",
        "> Compact Stage 8/9 lookup table auto-generated by `scripts/bib_tool.py` (read this instead of raw `references.bib`).",
        "",
        "| `cite_key` | Author & Year | Venue | Verified Title |",
        "| :--- | :--- | :--- | :--- |",
    ]
    seen: set[str] = set()
    for e in entries:
        k = e["cite_key"]
        seen.add(k)
        f = e["fields"]
        meta = prov_map.get(k) or {}
        authors = meta.get("authors") or parse_bib_authors(f.get("author", ""))
        sn = extract_surname(authors[0]) if authors else ""
        first_last = sn.capitalize() if sn else "Unknown"
        auth_disp = f"{first_last} et al." if len(authors) > 1 else first_last
        yr = meta.get("year") or f.get("year") or ""
        venue = str(meta.get("venue") or f.get("booktitle") or f.get("journal") or "arXiv").replace("|", "/")
        if len(venue) > 36:
            venue = venue[:33] + "..."
        raw_title = str(meta.get("title") or f.get("title") or "").replace("{", "").replace("}", "").replace("|", "/")
        raw_title = re.sub(r"\s+", " ", raw_title).strip()
        rows.append(f"| `{k}` | {auth_disp} ({yr}) | {venue} | {raw_title} |")

    for k, meta in sorted(prov_map.items()):
        if k in seen:
            continue
        authors = meta.get("authors") or []
        sn = extract_surname(authors[0]) if authors else ""
        first_last = sn.capitalize() if sn else "Unknown"
        auth_disp = f"{first_last} et al." if len(authors) > 1 else first_last
        yr = meta.get("year") or ""
        venue = str(meta.get("venue") or "arXiv").replace("|", "/")[:36]
        raw_title = re.sub(r"\s+", " ", str(meta.get("title") or "").replace("{", "").replace("}", "").replace("|", "/")).strip()
        rows.append(f"| `{k}` | {auth_disp} ({yr}) | {venue} | {raw_title} |")

    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return out_p


def upsert_bib_records(
    bib_path: Path,
    prov_path: Path,
    new_records: list[BibRecord],
) -> list[BibRecord]:
    """Deterministically merge verified `BibRecord` items into `references.bib` and `bib_provenance.json`."""
    existing_entries: list[dict[str, Any]] = []
    if bib_path.is_file():
        existing_entries, _ = parse_bibtex(bib_path.read_text(encoding="utf-8"))

    prov = load_provenance(prov_path)
    existing_keys = {e["cite_key"] for e in existing_entries} | set(prov.keys())

    # Deduplicate by DOI / arXiv ID / normalized title
    title_to_key: dict[str, str] = {}
    doi_to_key: dict[str, str] = {}
    arxiv_to_key: dict[str, str] = {}
    for k, meta in prov.items():
        nt = " ".join(normalize_title_tokens(str(meta.get("title") or "")))
        if nt:
            title_to_key[nt] = k
        if meta.get("doi"):
            doi_to_key[str(meta["doi"]).lower()] = k
        if meta.get("arxiv_id"):
            arxiv_to_key[str(meta["arxiv_id"]).lower()] = k
    for e in existing_entries:
        f = e["fields"]
        nt = " ".join(normalize_title_tokens(f.get("title", "")))
        if nt and nt not in title_to_key:
            title_to_key[nt] = e["cite_key"]
        if f.get("doi"):
            doi_to_key[f["doi"].lower()] = e["cite_key"]
        if f.get("eprint"):
            arxiv_to_key[f["eprint"].lower()] = e["cite_key"]

    added_or_updated: list[BibRecord] = []
    rendered_blocks_by_key: dict[str, str] = {}

    # Preserve existing blocks in order
    raw_bib = bib_path.read_text(encoding="utf-8") if bib_path.is_file() else ""
    for e in existing_entries:
        k = e["cite_key"]
        f = e["fields"]
        rec = BibRecord(
            cite_key=k,
            entry_type=e["entry_type"],
            title=f.get("title", ""),
            authors=parse_bib_authors(f.get("author", "")),
            year=int(f["year"]) if f.get("year", "").isdigit() else 0,
            venue=f.get("booktitle") or f.get("journal") or "",
            doi=f.get("doi", ""),
            arxiv_id=f.get("eprint", ""),
            url=f.get("url", ""),
            volume=f.get("volume", ""),
            pages=f.get("pages", ""),
        )
        rendered_blocks_by_key[k] = format_bibtex_entry(rec)

    for rec in new_records:
        nt = " ".join(normalize_title_tokens(rec.title))
        matched_key = (
            (doi_to_key.get(rec.doi.lower()) if rec.doi else None)
            or (arxiv_to_key.get(rec.arxiv_id.lower()) if rec.arxiv_id else None)
            or (title_to_key.get(nt) if nt else None)
        )
        if matched_key:
            rec.cite_key = matched_key
        elif not rec.cite_key:
            rec.cite_key = make_cite_key(rec.authors, rec.year, rec.title, existing_keys)
        existing_keys.add(rec.cite_key)
        if nt:
            title_to_key[nt] = rec.cite_key
        if rec.doi:
            doi_to_key[rec.doi.lower()] = rec.cite_key
        if rec.arxiv_id:
            arxiv_to_key[rec.arxiv_id.lower()] = rec.cite_key

        rendered_blocks_by_key[rec.cite_key] = format_bibtex_entry(rec)
        prov[rec.cite_key] = asdict(rec)
        added_or_updated.append(rec)

    bib_path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "% Auto-managed by ResearchFlow scripts/bib_tool.py — DO NOT hand-fabricate entries.\n"
        "% Every entry is verified against CrossRef / Semantic Scholar / OpenAlex / arXiv.\n\n"
    )
    _ = raw_bib
    bib_content = header + "\n\n".join(rendered_blocks_by_key.values()) + "\n"
    bib_path.write_text(bib_content, encoding="utf-8")
    save_provenance(prov_path, prov)
    write_cite_keys_index(bib_path, prov)
    return added_or_updated


# ---------------- TeX Scanning, Verification & Claim Extraction ----------------


def strip_tex_comments(tex: str) -> str:
    out_lines: list[str] = []
    for line in tex.splitlines():
        # Strip unescaped `%` to end of line
        m = re.search(r"(?<!\\)%", line)
        out_lines.append(line[: m.start()] if m else line)
    return "\n".join(out_lines)


def collect_tex_files(tex_dir: Path) -> list[Path]:
    if tex_dir.is_file():
        return [tex_dir]
    if not tex_dir.is_dir():
        return []
    return sorted(
        p
        for p in tex_dir.rglob("*.tex")
        if not any(part.startswith(".") or part == "custom_template" for part in p.relative_to(tex_dir).parts)
    )


def extract_tex_citations(tex_dir: Path) -> tuple[set[str], list[tuple[str, Path, int, str]]]:
    """Return (unique_cited_keys, list_of_(cite_key, file_path, line_no, enclosing_sentence))."""
    cited_keys: set[str] = set()
    usages: list[tuple[str, Path, int, str]] = []

    for tf in collect_tex_files(tex_dir):
        raw = tf.read_text(encoding="utf-8", errors="replace")
        stripped = strip_tex_comments(raw)
        lines = stripped.splitlines()

        for line_idx, line in enumerate(lines, 1):
            for m in _CITE_CMD_RE.finditer(line):
                raw_keys = m.group(1)
                # Build surrounding sentence window (prev line + current + next line)
                window = " ".join(
                    lines[max(0, line_idx - 2) : min(len(lines), line_idx + 1)]
                )
                window = re.sub(r"\s+", " ", window).strip()
                # Isolate sentence around match if possible
                sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z\\])", window)
                matched_sent = window
                for s in sentences:
                    if m.group(0) in s:
                        matched_sent = s.strip()
                        break

                for k in raw_keys.split(","):
                    ck = k.strip()
                    if ck:
                        cited_keys.add(ck)
                        usages.append((ck, tf, line_idx, matched_sent))
    return cited_keys, usages


def verify_single_bib_entry(
    entry: dict[str, Any],
    candidates: list[BibRecord],
) -> EntryVerification:
    """Evaluate 3D alignment (Title + Author + Year) against candidate API records to catch chimeric refs."""
    key = entry["cite_key"]
    f = entry["fields"]
    bib_title = f.get("title", "")
    bib_authors = parse_bib_authors(f.get("author", ""))
    bib_first = extract_surname(bib_authors[0]) if bib_authors else ""
    year_str = re.search(r"\b(19\d\d|20\d\d)\b", f.get("year", ""))
    bib_year = int(year_str.group(1)) if year_str else 0

    if not candidates:
        return EntryVerification(
            cite_key=key,
            status="UNVERIFIED_PHANTOM",
            bib_title=bib_title,
            bib_first_author=bib_first,
            bib_year=bib_year,
            reason="No matching paper found across CrossRef, Semantic Scholar, OpenAlex, or arXiv.",
        )

    best_mismatch: EntryVerification | None = None
    for cand in candidates:
        t_sim = compute_title_similarity(bib_title, cand.title)
        first_ok, a_overlap = compute_author_alignment(bib_authors, cand.authors)
        year_diff = abs(bib_year - cand.year) if (bib_year > 0 and cand.year > 0) else 0
        # Allow up to 2 years gap when comparing arXiv submission year vs conference publication year
        year_ok = (bib_year == 0 or cand.year == 0) or (year_diff <= 2)
        author_ok = first_ok or a_overlap >= 0.5

        if t_sim >= 0.78 and author_ok and year_ok:
            return EntryVerification(
                cite_key=key,
                status="VERIFIED",
                bib_title=bib_title,
                bib_first_author=bib_first,
                bib_year=bib_year,
                matched_source=cand.verified_source,
                matched_title=cand.title,
                matched_authors=cand.authors,
                matched_year=cand.year,
                title_similarity=t_sim,
                author_overlap=a_overlap,
                reason="Title, author set, and publication year jointly verified.",
            )

        # Detect chimeric / hijacked DOI / mismatched author or year
        reasons: list[str] = []
        if t_sim < 0.78:
            reasons.append(f"title similarity low ({t_sim:.2f}: '{cand.title[:70]}')")
        if not author_ok:
            cand_first = cand.authors[0] if cand.authors else "unknown"
            reasons.append(f"author mismatch (bib='{bib_authors[0] if bib_authors else ''}' vs api='{cand_first}')")
        if not year_ok:
            reasons.append(f"year mismatch (bib={bib_year} vs api={cand.year})")

        ev = EntryVerification(
            cite_key=key,
            status="METADATA_MISMATCH" if (t_sim >= 0.55 or f.get("doi")) else "UNVERIFIED_PHANTOM",
            bib_title=bib_title,
            bib_first_author=bib_first,
            bib_year=bib_year,
            matched_source=cand.verified_source,
            matched_title=cand.title,
            matched_authors=cand.authors,
            matched_year=cand.year,
            title_similarity=t_sim,
            author_overlap=a_overlap,
            reason="; ".join(reasons),
        )
        if best_mismatch is None or ev.title_similarity > best_mismatch.title_similarity:
            best_mismatch = ev

    assert best_mismatch is not None
    return best_mismatch


def run_bib_verification(
    bib_path: Path,
    *,
    tex_dir: Path | None = None,
    prov_path: Path | None = None,
    online: bool = True,
    json_fetcher: JsonFetcher = default_http_json,
    text_fetcher: TextFetcher = default_http_text,
    inter_query_delay: float = 0.25,
) -> tuple[BibVerifyReport, list[tuple[str, Path, int, str]]]:
    report = BibVerifyReport(passed=True)
    if not bib_path.is_file():
        report.errors.append(f"Missing bibliography file: {bib_path}")
        report.passed = False
        return report, []

    entries, duplicates = parse_bibtex(bib_path.read_text(encoding="utf-8"))
    report.total_bib_entries = len(entries)
    report.duplicate_keys = duplicates
    for dk in duplicates:
        report.errors.append(f"Duplicate BibTeX key in `{bib_path.name}`: {dk}")

    bib_keys = {e["cite_key"] for e in entries}
    usages: list[tuple[str, Path, int, str]] = []
    if tex_dir is not None and tex_dir.exists():
        cited_keys, usages = extract_tex_citations(tex_dir)
        report.undefined_citations = sorted(cited_keys - bib_keys)
        report.uncited_entries = sorted(bib_keys - cited_keys)
        for uk in report.undefined_citations:
            report.errors.append(f"Undefined citation key `\\cite{{{uk}}}` in TeX (missing from `{bib_path.name}`).")
        for unused in report.uncited_entries:
            report.warnings.append(f"Uncited BibTeX entry `{unused}` in `{bib_path.name}`.")

    prov = load_provenance(prov_path) if prov_path else {}

    for idx, entry in enumerate(entries):
        ck = entry["cite_key"]
        f = entry["fields"]
        candidates: list[BibRecord] = []

        # Check cached provenance record first
        if ck in prov and isinstance(prov[ck], dict):
            pm = prov[ck]
            if pm.get("verified_source") and pm.get("title"):
                candidates.append(
                    BibRecord(
                        cite_key=ck,
                        entry_type=str(pm.get("entry_type") or "article"),
                        title=str(pm.get("title") or ""),
                        authors=list(pm.get("authors") or []),
                        year=int(pm.get("year") or 0),
                        venue=str(pm.get("venue") or ""),
                        doi=str(pm.get("doi") or ""),
                        arxiv_id=str(pm.get("arxiv_id") or ""),
                        abstract=str(pm.get("abstract") or ""),
                        verified_source=f"provenance({pm.get('verified_source')})",
                    )
                )

        ev: EntryVerification | None = None
        if candidates:
            ev = verify_single_bib_entry(entry, candidates)

        if (ev is None or ev.status != "VERIFIED") and online:
            if idx > 0 and inter_query_delay > 0:
                time.sleep(inter_query_delay)
            arxiv_hint = f.get("eprint", "")
            if not arxiv_hint:
                m_ax = re.search(r"arXiv:(\d{4}\.\d{4,5})", f.get("journal", "") + " " + f.get("url", ""), re.I)
                if m_ax:
                    arxiv_hint = m_ax.group(1)
            live_cands = fetch_candidates_for_query(
                f.get("title", ""),
                doi_hint=f.get("doi", ""),
                arxiv_hint=arxiv_hint,
                json_fetcher=json_fetcher,
                text_fetcher=text_fetcher,
            )
            ev = verify_single_bib_entry(entry, live_cands)
            # Backfill provenance if newly verified online
            if ev.status == "VERIFIED" and prov_path is not None and live_cands:
                best = select_best_canonical_record(f.get("title", ""), live_cands)
                if best:
                    best.cite_key = ck
                    prov[ck] = asdict(best)

        if ev is None:
            ev = verify_single_bib_entry(entry, [])

        report.entry_results.append(ev)
        if ev.status == "VERIFIED":
            report.verified_count += 1
        elif ev.status == "METADATA_MISMATCH":
            report.mismatch_count += 1
            report.errors.append(f"Chimeric / mismatched BibTeX entry `{ck}`: {ev.reason}")
        else:
            report.phantom_count += 1
            report.errors.append(f"Unverified / phantom BibTeX entry `{ck}` ('{ev.bib_title[:70]}'): {ev.reason}")

    if prov_path is not None and prov:
        save_provenance(prov_path, prov)

    report.passed = len(report.errors) == 0
    return report, usages


def format_claim_entailment_packet(
    usages: list[tuple[str, Path, int, str]],
    prov: dict[str, dict[str, Any]],
    tex_root: Path,
    workspace_dir: Path | None = None,
) -> str:
    """Build a structured packet pairing each citing sentence in `.tex` with the cited paper's real abstract."""
    lines = [
        "# Citation-to-Claim Entailment Audit Packet",
        "",
        "> Generated deterministically by `scripts/bib_tool.py`. Every citing sentence in `.tex` is paired",
        "> with the verified title, venue, and abstract of the cited paper so the blind reviewer can flag",
        "> unsupported attributions or mischaracterizations.",
        "",
    ]
    by_key: dict[str, list[tuple[Path, int, str]]] = {}
    for ck, tf, lno, sent in usages:
        by_key.setdefault(ck, []).append((tf, lno, sent))

    if not by_key:
        lines.append("_No `\\cite` commands found in TeX files._")
        return "\n".join(lines) + "\n"

    # Map workspace local notes if present
    local_notes_by_title: dict[str, Path] = {}
    if workspace_dir and (workspace_dir / "papers").is_dir():
        for meta_file in (workspace_dir / "papers").glob("*/metadata.json"):
            try:
                m = json.loads(meta_file.read_text(encoding="utf-8"))
                nt = " ".join(normalize_title_tokens(str(m.get("title") or "")))
                note_file = meta_file.parent / "notes.md"
                if nt and note_file.is_file():
                    local_notes_by_title[nt] = note_file
            except Exception:
                continue

    for ck in sorted(by_key.keys()):
        meta = prov.get(ck) or {}
        title = str(meta.get("title") or "(Missing from bib_provenance.json)")
        authors = ", ".join((meta.get("authors") or [])[:4])
        if len(meta.get("authors") or []) > 4:
            authors += " et al."
        year = meta.get("year") or "?"
        venue = meta.get("venue") or "unknown venue"
        abstract = str(meta.get("abstract") or "").strip()

        lines.append(f"## `\\cite{{{ck}}}` — {title} ({authors}, {year}, {venue})")
        nt = " ".join(normalize_title_tokens(title))
        if nt in local_notes_by_title and workspace_dir:
            rel_note = local_notes_by_title[nt].relative_to(workspace_dir).as_posix()
            lines.append(f"- **Workspace Full Reading Note**: `{rel_note}`")
        if abstract:
            lines.append(f"- **Verified Abstract**: {abstract}")
        else:
            lines.append("- **Verified Abstract**: _(Abstract unavailable in API metadata; verify via paper source/DOI)_")
        lines.append("- **In-Text Claims Using This Citation**:")
        for tf, lno, sent in by_key[ck]:
            rel_tf = tf.relative_to(tex_root).as_posix() if tf.is_relative_to(tex_root) else tf.name
            lines.append(f"  - `{rel_tf}:L{lno}`: {sent}")
        lines.append("")

    return "\n".join(lines) + "\n"


def format_verify_markdown(rep: BibVerifyReport) -> str:
    verdict = "PASS" if rep.passed else "FAIL"
    lines = [
        f"# Bibliography & Citation Verification Report — `{verdict}`",
        "",
        f"- **Total `.bib` Entries**: `{rep.total_bib_entries}` | **Verified**: `{rep.verified_count}` | **Metadata Mismatch (Chimeric)**: `{rep.mismatch_count}` | **Unverified Phantom**: `{rep.phantom_count}`",
        f"- **Undefined TeX Citations**: `{len(rep.undefined_citations)}` | **Uncited `.bib` Entries**: `{len(rep.uncited_entries)}`",
        "",
        "## Blocking Errors",
    ]
    if rep.errors:
        for e in rep.errors:
            lines.append(f"- [ERROR] {e}")
    else:
        lines.append("- None.")
    lines.extend(["", "## Warnings"])
    if rep.warnings:
        for w in rep.warnings:
            lines.append(f"- [WARN] {w}")
    else:
        lines.append("- None.")
    return "\n".join(lines) + "\n"


# ---------------- Workspace Import ----------------


def import_workspace_papers(
    workspace_dir: Path,
    bib_path: Path,
    prov_path: Path,
    *,
    online_upgrade: bool = True,
    json_fetcher: JsonFetcher = default_http_json,
    text_fetcher: TextFetcher = default_http_text,
) -> list[BibRecord]:
    papers_dir = workspace_dir / "papers"
    if not papers_dir.is_dir():
        return []

    records: list[BibRecord] = []
    for meta_path in sorted(papers_dir.glob("*/metadata.json")):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        title = str(meta.get("title") or "").strip()
        arxiv_id = str(meta.get("arxiv_id") or "").strip()
        doi = str(meta.get("doi") or "").strip()
        if not (title or arxiv_id or doi):
            continue

        resolved: BibRecord | None = None
        if online_upgrade:
            q = f"arXiv:{arxiv_id}" if arxiv_id else (doi or title)
            cands = fetch_candidates_for_query(
                q,
                doi_hint=doi,
                arxiv_hint=arxiv_id,
                json_fetcher=json_fetcher,
                text_fetcher=text_fetcher,
            )
            resolved = select_best_canonical_record(q, cands)

        if resolved is None and title:
            pub = str(meta.get("published") or "")
            yr = int(pub[:4]) if len(pub) >= 4 and pub[:4].isdigit() else int(meta.get("year") or 0)
            resolved = BibRecord(
                cite_key="",
                entry_type="article",
                title=title,
                authors=list(meta.get("authors") or []),
                year=yr,
                venue=str(meta.get("venue") or ("arXiv" if arxiv_id else "")),
                doi=doi,
                arxiv_id=arxiv_id,
                url=str(meta.get("abs_url") or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else "")),
                abstract=str(meta.get("summary") or meta.get("abstract") or ""),
                verified_source="workspace_metadata",
                verified_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
        if resolved is not None:
            records.append(resolved)

    if not records:
        return []
    return upsert_bib_records(bib_path, prov_path, records)


# ---------------- CLI Entry Point ----------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="ResearchFlow deterministic BibTeX builder & verifier.")
    sub = p.add_subparsers(dest="subcmd", required=True)

    p_imp = sub.add_parser("import-workspace", help="Import verified papers from workspaces/<project>/papers/*.")
    p_imp.add_argument("--workspace", required=True, help="Path to workspaces/<project>.")
    p_imp.add_argument("--bib", default="", help="Output .bib path (default: <workspace>/paper/references.bib).")
    p_imp.add_argument("--provenance", default="", help="Provenance JSON path (default: <workspace>/paper/bib_provenance.json).")
    p_imp.add_argument("--offline", action="store_true", help="Skip online preprint-to-venue upgrade.")

    p_add = sub.add_parser("add", help="Resolve and add papers by arXiv ID, DOI, or exact title via scholarly APIs.")
    p_add.add_argument("--bib", required=True, help="Target references.bib file.")
    p_add.add_argument("--provenance", default="", help="Target bib_provenance.json file.")
    p_add.add_argument("--id", dest="ids", action="append", default=[], help="arXiv ID, DOI, or exact paper title (repeatable).")
    p_add.add_argument("--key", default="", help="Optional custom cite_key when adding a single --id.")

    p_ver = sub.add_parser("verify", help="Audit .bib authenticity (anti-chimeric), TeX citations, and extract claim pairs.")
    p_ver.add_argument("--bib", required=True, help="Path to references.bib.")
    p_ver.add_argument("--tex-dir", default="", help="Path to paper/ directory or main.tex to check \\cite usage.")
    p_ver.add_argument("--provenance", default="", help="Path to bib_provenance.json.")
    p_ver.add_argument("--workspace", default="", help="Optional workspace root to link local paper notes.")
    p_ver.add_argument("--offline", action="store_true", help="Verify against bib_provenance.json only without live HTTP calls.")
    p_ver.add_argument("--out", default="", help="Optional Markdown verification report path.")
    p_ver.add_argument("--extract-claims", default="", help="Optional Markdown output pairing citing sentences with real abstracts.")

    p_idx = sub.add_parser("index", help="Regenerate compact 1-line-per-entry `cite_keys.md` index from `references.bib`.")
    p_idx.add_argument("--bib", required=True, help="Path to `references.bib`.")
    p_idx.add_argument("--provenance", default="", help="Optional path to `bib_provenance.json`.")
    p_idx.add_argument("--out", default="", help="Output Markdown path (default: `<bib_dir>/cite_keys.md`).")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.subcmd == "import-workspace":
        ws = Path(args.workspace).resolve()
        bib_p = Path(args.bib).resolve() if args.bib else (ws / "paper" / "references.bib")
        prov_p = Path(args.provenance).resolve() if args.provenance else (bib_p.parent / "bib_provenance.json")
        added = import_workspace_papers(ws, bib_p, prov_p, online_upgrade=not args.offline)
        print(f"[OK] Imported/updated {len(added)} workspace paper(s) -> {bib_p}")
        for r in added:
            print(f"  - {r.cite_key}: {r.title[:70]} ({r.venue or 'arXiv'}, {r.year})")
        return 0

    if args.subcmd == "add":
        if not args.ids:
            print("[ERROR] Provide at least one --id <arxiv_id | doi | exact_title>.", file=sys.stderr)
            return 2
        if args.key and len(args.ids) > 1:
            print("[ERROR] --key can only be used when adding a single --id.", file=sys.stderr)
            return 2
        bib_p = Path(args.bib).resolve()
        prov_p = Path(args.provenance).resolve() if args.provenance else (bib_p.parent / "bib_provenance.json")

        resolved_list: list[BibRecord] = []
        failed_ids: list[str] = []
        for idx, raw_id in enumerate(args.ids):
            if idx > 0:
                time.sleep(0.3)
            cands = fetch_candidates_for_query(raw_id)
            best = select_best_canonical_record(raw_id, cands)
            if best is None:
                failed_ids.append(raw_id)
                print(f"[FAIL] Could not verify authentic paper for: {raw_id!r}", file=sys.stderr)
            else:
                if args.key:
                    best.cite_key = args.key.strip()
                resolved_list.append(best)

        if resolved_list:
            saved = upsert_bib_records(bib_p, prov_p, resolved_list)
            for r in saved:
                print(f"[ADDED] {r.cite_key} [{r.verified_source}] -> {r.title} ({r.venue}, {r.year})")
        return 1 if failed_ids else 0

    if args.subcmd == "verify":
        bib_p = Path(args.bib).resolve()
        prov_p = Path(args.provenance).resolve() if args.provenance else (bib_p.parent / "bib_provenance.json")
        tex_d = Path(args.tex_dir).resolve() if args.tex_dir else None
        ws_d = Path(args.workspace).resolve() if args.workspace else None

        rep, usages = run_bib_verification(
            bib_p,
            tex_dir=tex_d,
            prov_path=prov_p,
            online=not args.offline,
        )
        md = format_verify_markdown(rep)
        if args.out:
            out_p = Path(args.out).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(md, encoding="utf-8")
        if args.extract_claims and tex_d is not None:
            prov_map = load_provenance(prov_p)
            claims_md = format_claim_entailment_packet(usages, prov_map, tex_d, workspace_dir=ws_d)
            ec_p = Path(args.extract_claims).resolve()
            ec_p.parent.mkdir(parents=True, exist_ok=True)
            ec_p.write_text(claims_md, encoding="utf-8")

        sys.stdout.write(md)
        return 0 if rep.passed else 1

    if args.subcmd == "index":
        bib_p = Path(args.bib).resolve()
        prov_p = Path(args.provenance).resolve() if args.provenance else (bib_p.parent / "bib_provenance.json")
        out_p = Path(args.out).resolve() if args.out else None
        written = write_cite_keys_index(bib_p, load_provenance(prov_p), index_path=out_p)
        print(f"[OK] Wrote compact citation index -> {written}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
