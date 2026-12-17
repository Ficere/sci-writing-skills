#!/usr/bin/env python3
"""Shared core for the bilingual terminology-library Skill.

No third-party dependencies (Python 3.9+). The module keeps every output file
consistent: load/save, normalisation, cross-reference validation, audit rules,
and a small but general change-operation engine that records before/after
states for every edit. Case content is always supplied by the caller; this
module contains no domain answers.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import re
from pathlib import Path

SCHEMA_TERMS = "writing25-terms@1.0"
SCHEMA_PENDING = "writing25-pending@1.0"
SCHEMA_SOURCES = "writing25-sources@1.0"
SCHEMA_EVIDENCE = "writing25-evidence@1.0"
SCHEMA_CHANGES = "writing25-changes@1.0"
SCHEMA_RUNLOG = "writing25-runlog@1.0"

SUPPORT_TYPES = {"term_usage", "definition", "bilingual_mapping"}
TERM_REQUIRED = ["term_id", "zh", "en", "subfield", "definition", "usage_boundary",
                 "aliases", "evidence_ids", "status", "status_reason"]
SOURCE_REQUIRED = ["source_id", "work_id", "title", "language", "url", "access",
                   "reading_scope", "excerpts"]
EXCERPT_REQUIRED = ["excerpt_id", "quote", "locator"]
EVIDENCE_REQUIRED = ["evidence_id", "term_id", "source_id", "excerpt_id", "quote",
                     "locator", "support_type", "concept_note"]
CHANGE_REQUIRED = ["change_id", "date", "type", "reason", "actor"]
ACCESS_OK = {"full_text", "partial_text", "abstract_only", "metadata_only", "unread"}


def utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- normalisation
_PAREN = re.compile(r"[（(][^）)]*[）)]")
_DASH = re.compile(r"[\-_/]+")
_SPACE = re.compile(r"\s+")


def norm_en(value: str) -> str:
    s = (value or "").strip().lower()
    s = _PAREN.sub(" ", s)
    s = s.replace("’", "'").replace("–", "-").replace("—", "-")
    s = _DASH.sub(" ", s)
    s = _SPACE.sub(" ", s).strip()
    # conservative singularisation for term keys only
    if len(s) > 3 and s.endswith("s") and not s.endswith(("ss", "us", "is", "sis", "ics", "ness")):
        s = s[:-1]
    return s


def norm_zh(value: str) -> str:
    s = _PAREN.sub("", (value or "").strip())
    s = s.replace("·", "").replace(" ", "").replace("\u3000", "")
    return s


def term_keys(term: dict) -> list[str]:
    keys = []
    for field in ("en", "zh"):
        v = term.get(field) or ""
        k = norm_en(v) if field == "en" else norm_zh(v)
        if k:
            keys.append(f"{field}:{k}")
    for a in term.get("aliases") or []:
        k = norm_en(a) if _looks_ascii(a) else norm_zh(a)
        if k:
            keys.append(f"{'en' if _looks_ascii(a) else 'zh'}:{k}")
    return keys


def _looks_ascii(s: str) -> bool:
    return all(ord(c) < 128 or c in "·–—’" for c in (s or ""))


# --------------------------------------------------------------- library loading
def empty_library(library_id: str, domain: str, subfield: str, version: str = "0.1.0") -> dict:
    now = utcnow()
    base = {"library_id": library_id, "library_version": version,
            "domain": domain, "subfield": subfield, "updated_at": now}
    return {
        "terms": {"schema_version": SCHEMA_TERMS, **base, "scope": [], "terms": []},
        "pending": {"schema_version": SCHEMA_PENDING, **base, "terms": []},
        "sources": {"schema_version": SCHEMA_SOURCES, **base, "frozen_at": now, "sources": []},
        "evidence": {"schema_version": SCHEMA_EVIDENCE, **base, "evidence": []},
        "changes": {"schema_version": SCHEMA_CHANGES, **base, "changes": []},
        "runlog": {"schema_version": SCHEMA_RUNLOG, **base, "runs": []},
    }


def read_library(directory, prefix="") -> dict:
    """Read the six JSON files from a directory. Missing files become empty."""
    d = Path(directory)
    out = {}
    for key, fname in (("terms", "terms.json"), ("pending", "pending.json"),
                       ("sources", "sources.json"), ("evidence", "evidence.json"),
                       ("changes", "changes.json"), ("runlog", "run-log.json")):
        p = d / (prefix + fname)
        if p.exists():
            out[key] = load_json(p)
        else:
            out[key] = None
    return out


def write_library(directory, docs: dict) -> None:
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    for key, fname in (("terms", "terms.json"), ("pending", "pending.json"),
                       ("sources", "sources.json"), ("evidence", "evidence.json"),
                       ("changes", "changes.json"), ("runlog", "run-log.json")):
        if docs.get(key) is not None:
            save_json(d / fname, docs[key])


def all_terms(docs: dict):
    """Collected terms followed by pending terms."""
    return list(docs["terms"].get("terms") or []) + list(docs["pending"].get("terms") or [])


def find_term(docs: dict, term_id: str):
    for container in ("terms", "pending"):
        for t in docs[container].get("terms") or []:
            if t.get("term_id") == term_id:
                return container, t
    return None, None


def find_source(docs: dict, source_id: str):
    for s in docs["sources"].get("sources") or []:
        if s.get("source_id") == source_id:
            return s
    return None


def find_excerpt(docs: dict, source_id: str, excerpt_id: str):
    s = find_source(docs, source_id)
    if not s:
        return None
    for e in s.get("excerpts") or []:
        if e.get("excerpt_id") == excerpt_id:
            return e
    return None


def find_evidence(docs: dict, evidence_id: str):
    for e in docs["evidence"].get("evidence") or []:
        if e.get("evidence_id") == evidence_id:
            return e
    return None


# ----------------------------------------------------------------- validation
def _check_refs(docs):
    errors, warnings = [], []
    terms = docs["terms"].get("terms") or []
    pending = docs["pending"].get("terms") or []
    sources = docs["sources"].get("sources") or []
    evidence = docs["evidence"].get("evidence") or []
    changes = docs["changes"].get("changes") or []

    seen = {}
    for t in terms + pending:
        tid = t.get("term_id")
        if not tid:
            errors.append(f"term without term_id: {t.get('zh')!r}/{t.get('en')!r}")
            continue
        if tid in seen:
            errors.append(f"duplicate term_id {tid}")
        seen[tid] = t
        for f in TERM_REQUIRED:
            if f not in t:
                errors.append(f"{tid}: missing field {f}")
        if t.get("status") not in ("collected", "pending"):
            errors.append(f"{tid}: bad status {t.get('status')!r}")
        if not isinstance(t.get("aliases"), list) or not isinstance(t.get("evidence_ids"), list):
            errors.append(f"{tid}: aliases/evidence_ids must be lists")
        if t.get("status") == "pending" and not (t.get("status_reason") or "").strip():
            errors.append(f"{tid}: pending entry needs status_reason")
        if not (t.get("zh") or "").strip() or not (t.get("en") or "").strip():
            warnings.append(f"{tid}: empty zh/en (allowed only for pending)")
        for eid in t.get("evidence_ids") or []:
            if eid not in {e.get("evidence_id") for e in evidence}:
                errors.append(f"{tid}: dangling evidence_id {eid}")

    # duplicate canonical forms among collected terms
    keys = {}
    for t in terms:
        for k in term_keys(t):
            if k.startswith(("en:", "zh:")):
                if k in keys and keys[k] != t.get("term_id"):
                    warnings.append(f"duplicate canonical key {k!r}: {keys[k]} vs {t.get('term_id')}")
                keys.setdefault(k, t.get("term_id"))

    src_ids = {}
    ex_ids = {}
    for s in sources:
        sid = s.get("source_id")
        if not sid:
            errors.append("source without source_id")
            continue
        if sid in src_ids:
            errors.append(f"duplicate source_id {sid}")
        src_ids[sid] = s
        for f in SOURCE_REQUIRED:
            if f not in s:
                errors.append(f"{sid}: missing field {f}")
        if s.get("access") not in ACCESS_OK:
            warnings.append(f"{sid}: unexpected access value {s.get('access')!r}")
        for e in s.get("excerpts") or []:
            eid = e.get("excerpt_id")
            if not eid:
                errors.append(f"{sid}: excerpt without excerpt_id")
                continue
            if eid in ex_ids:
                errors.append(f"duplicate excerpt_id {eid}")
            ex_ids[eid] = (sid, e)
            for f in EXCERPT_REQUIRED:
                if not (e.get(f) or "").strip():
                    errors.append(f"{eid}: missing/empty {f}")

    ev_ids = set()
    for e in evidence:
        eid = e.get("evidence_id")
        if not eid:
            errors.append("evidence without evidence_id")
            continue
        if eid in ev_ids:
            errors.append(f"duplicate evidence_id {eid}")
        ev_ids.add(eid)
        for f in EVIDENCE_REQUIRED:
            if f not in e:
                errors.append(f"{eid}: missing field {f}")
        if e.get("support_type") not in SUPPORT_TYPES:
            errors.append(f"{eid}: bad support_type {e.get('support_type')!r}")
        if e.get("term_id") not in seen:
            errors.append(f"{eid}: dangling term_id {e.get('term_id')}")
        if e.get("source_id") not in src_ids:
            errors.append(f"{eid}: dangling source_id {e.get('source_id')}")
        else:
            ex = find_excerpt(docs, e.get("source_id"), e.get("excerpt_id"))
            if not ex:
                errors.append(f"{eid}: excerpt {e.get('excerpt_id')} not in {e.get('source_id')}")
            else:
                if (e.get("quote") or "").strip() != (ex.get("quote") or "").strip():
                    errors.append(f"{eid}: quote does not match excerpt {ex.get('excerpt_id')} verbatim")
                if (e.get("locator") or "").strip() != (ex.get("locator") or "").strip():
                    warnings.append(f"{eid}: locator differs from excerpt locator (kept as evidence-level locator)")

    for c in changes:
        for f in CHANGE_REQUIRED:
            if not (c.get(f) not in (None, "")):
                errors.append(f"change {c.get('change_id')}: missing {f}")
        for eid in c.get("evidence_ids") or []:
            if eid not in ev_ids:
                errors.append(f"change {c.get('change_id')}: dangling evidence_id {eid}")
    return errors, warnings


def validate_library(docs: dict, target_count: int | None = None,
                     require_version: str | None = None) -> dict:
    """Full contract check. Returns {ok, errors, warnings, stats}."""
    errors, warnings = [], []
    for key in ("terms", "pending", "sources", "evidence", "changes", "runlog"):
        if docs.get(key) is None:
            errors.append(f"missing file section: {key}")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "stats": {}}

    terms = docs["terms"].get("terms") or []
    pending = docs["pending"].get("terms") or []
    sources = docs["sources"].get("sources") or []
    evidence = docs["evidence"].get("evidence") or []
    changes = docs["changes"].get("changes") or []
    runs = docs["runlog"].get("runs") or []

    if not docs["terms"].get("library_version"):
        errors.append("terms.json missing library_version")
    if require_version and docs["terms"].get("library_version") != require_version:
        errors.append(f"library_version {docs['terms'].get('library_version')} != {require_version}")
    versions = {docs[k].get("library_version") for k in
                ("terms", "pending", "sources", "evidence", "changes", "runlog")}
    if len(versions) > 1:
        errors.append(f"inconsistent library_version across files: {sorted(v for v in versions if v)}")
    for t in pending:
        if t.get("status") != "pending":
            errors.append(f"{t.get('term_id')}: entry in pending.json must have status=pending")
    for r in runs:
        for f in ("run_id", "case_id", "mode", "started_at", "ended_at", "model", "network"):
            if f not in r:
                errors.append(f"run-log run {r.get('run_id')}: missing {f}")

    ref_errors, ref_warnings = _check_refs(docs)
    errors += ref_errors
    warnings += ref_warnings

    if target_count is not None and len(terms) < target_count:
        warnings.append(f"collected {len(terms)} < target {target_count} (allowed only with stated reason)")
    stats = {
        "collected": len(terms),
        "pending": len(pending),
        "sources": len(sources),
        "excerpts": sum(len(s.get("excerpts") or []) for s in sources),
        "evidence": len(evidence),
        "changes": len(changes),
        "runs": len(runs),
        "evidence_by_type": {st: sum(1 for e in evidence if e.get("support_type") == st)
                             for st in sorted(SUPPORT_TYPES)},
    }
    return {"ok": not errors, "errors": errors, "warnings": warnings, "stats": stats}


def _near_dup(kind: str, a: str, b: str) -> bool:
    if not a or not b or a == b:
        return False
    if kind == "zh":
        short, long = (a, b) if len(a) <= len(b) else (b, a)
        return len(norm_zh(short)) >= 2 and norm_zh(short) in norm_zh(long)
    # English: the shorter token sequence is a contiguous subsequence of the
    # longer one and every extra token is an acronym / method qualifier (BET, BJH, DFT ...).
    ta, tb = norm_en(a).split(" "), norm_en(b).split(" ")
    short, long = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    raw = a if len(ta) <= len(tb) else b
    if not short or len(short) == len(long):
        return False
    for start in range(len(long) - len(short) + 1):
        if long[start:start + len(short)] != short:
            continue
        extra = long[:start] + long[start + len(short):]
        if all(tok.isupper() or (len(tok) <= 5 and tok in {"bet", "bjh", "dft", "ssa", "psd", "nl", "gcmc"}) for tok in extra):
            return True
    return False


# -------------------------------------------------------------------- audit
def _quote_mentions(term: dict, quote: str) -> bool:
    q = (quote or "").lower()
    for field in ("en", "zh"):
        v = (term.get(field) or "").strip()
        if not v:
            continue
        if field == "en":
            if norm_en(v) and norm_en(v) in norm_en(q):
                return True
        else:
            if norm_zh(v) and norm_zh(v) in norm_zh(q):
                return True
    return False


_MAP_RULES = [
    ("孔径分布", ["size distribution", "pore size"]),
    ("孔容", ["volume"]),
    ("等温线", ["isotherm"]),
    ("表面积", ["surface area"]),
    ("滞后", ["hysteresis"]),
    ("迟滞", ["hysteresis"]),
    ("大孔", ["macro"]),
    ("介孔", ["meso"]),
    ("微孔", ["micro"]),
]


def audit_library(docs: dict) -> list[dict]:
    """Rule-based audit of a table + evidence. Returns issue dicts."""
    issues = []

    def add(code, severity, target, message, suggestion="", evidence=""):
        issues.append({"code": code, "severity": severity, "target": target,
                       "message": message, "suggestion": suggestion, "evidence": evidence})

    terms = docs["terms"].get("terms") or []
    pending = docs["pending"].get("terms") or []
    sources = docs["sources"].get("sources") or []
    evidence = docs["evidence"].get("evidence") or []
    by_ev = {e.get("evidence_id"): e for e in evidence}
    by_src = {s.get("source_id"): s for s in sources}

    # 1. duplicate keys (canonical or alias vs canonical)
    seen = {}
    for t in terms + pending:
        for k in term_keys(t):
            if k in seen and seen[k] != t.get("term_id"):
                add("duplicate_term", "error", t.get("term_id"),
                    f"{k!r} already used by {seen[k]}",
                    "merge the duplicate into the canonical entry and record the old id destination")
            else:
                seen[k] = t.get("term_id")

    # 1b. near duplicates: zh substring containment or English qualifier-prefix
    all_forms = []
    for t in terms + pending:
        for f in [("zh", t.get("zh")), ("en", t.get("en"))] + [("zh" if not _looks_ascii(a) else "en", a) for a in (t.get("aliases") or [])]:
            if f[1]:
                all_forms.append((t.get("term_id"), f[0], f[1]))
    for i in range(len(all_forms)):
        for j in range(i + 1, len(all_forms)):
            ta, ka, va = all_forms[i]
            tb, kb, vb = all_forms[j]
            if ta == tb or ka != kb:
                continue
            if _near_dup(ka, va, vb):
                add("duplicate_term", "error", tb,
                    f"{kb} {vb!r} is a near-duplicate of {ta} ({va!r})",
                    "merge the variants into one entry and keep the other form as an alias")
                break

    for t in terms + pending:
        tid = t.get("term_id")
        evs = [by_ev[e] for e in (t.get("evidence_ids") or []) if e in by_ev]
        # 2. evidence presence (collected entries only; pending entries may have none)
        if t.get("status") == "collected" and not evs:
            add("no_evidence", "error", tid, "no evidence attached",
                "attach verbatim excerpts with source+locator, or move to pending with a reason")
        # 3. keyword-only evidence
        if evs and all(e.get("support_type") == "term_usage" for e in evs):
            mentions = any(_quote_mentions(t, e.get("quote") or "") for e in evs)
            if not mentions:
                add("keyword_only", "warning", tid,
                    "all evidence is term_usage and the term itself is not in the quoted text",
                    "find a definition or bilingual-mapping excerpt; otherwise pending")
        # 4. no definition evidence
        if evs and not any(e.get("support_type") in ("definition", "bilingual_mapping") for e in evs):
            add("no_definition_evidence", "info", tid,
                "only term_usage excerpts; no definition/bilingual mapping evidence",
                "add a definition or standard term entry if available")
        # 5. dangling evidence / source
        for e in evs:
            if e.get("source_id") not in by_src:
                add("dangling_source", "error", tid, f"evidence {e.get('evidence_id')} points to missing source {e.get('source_id')}")
            ex = find_excerpt(docs, e.get("source_id"), e.get("excerpt_id"))
            if ex is None:
                add("missing_excerpt", "error", tid, f"evidence {e.get('evidence_id')} excerpt not found")
            elif (e.get("quote") or "").strip() != (ex.get("quote") or "").strip():
                add("quote_mismatch", "error", tid, f"evidence {e.get('evidence_id')} quote differs from source excerpt")
        # 6. bilingual mapping heuristic
        zh, en = (t.get("zh") or ""), (t.get("en") or "").lower()
        for zh_key, en_keys in _MAP_RULES:
            if zh_key in zh and not any(k in en for k in en_keys):
                add("mapping_suspect", "error", tid,
                    f"zh {zh!r} should map to an English form containing {en_keys}, got {en!r}",
                    "verify the canonical English term against a bilingual source")
                break
        # 7. unit sanity for pore-size thresholds
        blob = " ".join([t.get("definition") or "", t.get("usage_boundary") or ""])
        if re.search(r"(2|50)\s*(μm|um|微米)", blob) and re.search(r"(孔径|孔宽|pore)", blob):
            add("unit_suspect", "error", tid,
                "pore-size thresholds use μm where nm is expected (2 nm / 50 nm)",
                "check the threshold unit against the standard source")
        # 8. empty boundary
        if not (t.get("usage_boundary") or "").strip():
            add("missing_boundary", "warning", tid, "usage_boundary is empty",
                "state when the term applies and when it must not be used")
        # 9. unread/unsupported source access
        for e in evs:
            s = by_src.get(e.get("source_id"))
            if s and s.get("access") == "unread":
                add("unread_source", "error", tid, f"evidence {e.get('evidence_id')} cites an unread source")
            if s and s.get("access") == "metadata_only":
                add("metadata_only", "warning", tid,
                    f"evidence {e.get('evidence_id')} cites a source read only as metadata")

    # 10. duplicate sources (same work_id or same title)
    work_seen = {}
    for s in sources:
        wid = (s.get("work_id") or "").strip().lower()
        title = norm_en(s.get("title") or "")
        for key in [k for k in (wid, title) if k]:
            if key in work_seen and work_seen[key] != s.get("source_id"):
                add("duplicate_source", "warning", s.get("source_id"),
                    f"same work as {work_seen[key]} (key={key!r})",
                    "merge the two entry points into one source_id with alt_urls and re-point evidence")
            else:
                work_seen.setdefault(key, s.get("source_id"))
        if not (s.get("reading_scope") or "").strip():
            add("missing_reading_scope", "warning", s.get("source_id"), "reading_scope is empty")

    # 11. evidence not referenced by any term
    referenced = set()
    for t in terms + pending:
        referenced.update(t.get("evidence_ids") or [])
    for e in evidence:
        if e.get("evidence_id") not in referenced:
            add("orphan_evidence", "info", e.get("evidence_id"), "evidence is not linked from any term")

    return issues


# ------------------------------------------------------------- change engine
class ChangeEngine:
    def __init__(self, docs: dict, version: str, date: str | None = None, actor: str = "agent"):
        self.docs = copy.deepcopy(docs)
        self.version = version
        self.date = date or _dt.date.today().isoformat()
        self.actor = actor
        self._ensure_ids()

    def _ensure_ids(self):
        self.docs["terms"].setdefault("terms", [])
        self.docs["pending"].setdefault("terms", [])
        self.docs["sources"].setdefault("sources", [])
        self.docs["evidence"].setdefault("evidence", [])
        self.docs["changes"].setdefault("changes", [])

    def _next(self, prefix, items, field):
        n = 0
        for it in items:
            v = str(it.get(field) or "")
            m = re.search(r"(\d+)$", v)
            if m:
                n = max(n, int(m.group(1)))
        return f"{prefix}-{n + 1:03d}"

    def next_change_id(self):
        return self._next("CH", self.docs["changes"]["changes"], "change_id")

    def next_evidence_id(self):
        return self._next("EV", self.docs["evidence"]["evidence"], "evidence_id")

    def next_term_id(self):
        allt = all_terms(self.docs)
        if not allt:
            return "T-001"
        prefixes = {re.sub(r"-?\d+$", "", t.get("term_id") or "T") for t in allt}
        prefix = sorted(p for p in prefixes if p)[0] if prefixes else "T"
        n = 0
        for t in allt:
            m = re.search(r"(\d+)$", t.get("term_id") or "")
            if m:
                n = max(n, int(m.group(1)))
        return f"{prefix}-{n + 1:03d}"

    def record(self, typ, reason, before=None, after=None, term_id=None,
               related=None, evidence_ids=None, evidence=""):
        self.docs["changes"]["changes"].append({
            "change_id": self.next_change_id(), "date": self.date, "type": typ,
            "term_id": term_id or "", "related_term_ids": related or [],
            "before": before, "after": after, "reason": reason,
            "evidence_ids": evidence_ids or [], "actor": self.actor, "evidence": evidence,
        })

    def find(self, term_id):
        return find_term(self.docs, term_id)

    def apply(self, expected, op):
        """Apply one operation dict. Returns a short result note. Raises ValueError on bad ops."""
        name = op.get("op")
        reason = op.get("reason") or ""
        evs = op.get("evidence_ids") or []
        if name == "merge_term":
            src_id, dst_id = op["from"], op["into"]
            loc, src = self.find(src_id)
            loc2, dst = self.find(dst_id)
            if not src or not dst:
                raise ValueError(f"merge_term: missing term ({src_id} or {dst_id})")
            if src_id == dst_id:
                raise ValueError("merge_term: from == into")
            before = {"term_id": src_id, "zh": src.get("zh"), "en": src.get("en"),
                      "aliases": list(src.get("aliases") or [])}
            # move evidence, aliases, merged_from
            for e in self.docs["evidence"]["evidence"]:
                if e.get("term_id") == src_id:
                    e["term_id"] = dst_id
            for eid in src.get("evidence_ids") or []:
                if eid not in dst.setdefault("evidence_ids", []):
                    dst["evidence_ids"].append(eid)
            for a in [src.get("zh"), src.get("en")] + list(src.get("aliases") or []):
                if a and a not in dst.setdefault("aliases", []) and not _same_text(a, dst.get("zh"), dst.get("en")):
                    dst["aliases"].append(a)
            if src_id not in dst.setdefault("merged_from", []):
                dst["merged_from"].append(src_id)
            if loc == "terms":
                got = self.docs["terms"]["terms"]
            else:
                got = self.docs["pending"]["terms"]
            got[:] = [t for t in got if t.get("term_id") != src_id]
            dst["last_updated_version"] = self.version
            self.record("merge", reason, before=before,
                        after={"into": dst_id, "aliases_added": [a for a in dst.get("aliases") or [] if a in [src.get("zh"), src.get("en")] + list(src.get("aliases") or [])]},
                        term_id=dst_id, related=[src_id], evidence_ids=evs)
            return f"merged {src_id} -> {dst_id}"

        if name == "set_field":
            tid = op["term_id"]
            loc, t = self.find(tid)
            if not t:
                raise ValueError(f"set_field: unknown term {tid}")
            field = op["field"]
            before = {field: t.get(field)}
            t[field] = op["value"]
            t["last_updated_version"] = self.version
            self.record("modify" if loc == "terms" else "pending", reason, before=before,
                        after={field: op["value"]}, term_id=tid, evidence_ids=evs)
            return f"set {tid}.{field}"

        if name == "add_alias":
            tid, alias = op["term_id"], op["alias"]
            loc, t = self.find(tid)
            if not t:
                raise ValueError(f"add_alias: unknown term {tid}")
            aliases = t.setdefault("aliases", [])
            if alias in aliases:
                return f"alias {alias!r} already on {tid} (no change)"
            before = {"aliases": list(aliases)}
            aliases.append(alias)
            t["last_updated_version"] = self.version
            self.record("alias_add", reason, before=before, after={"aliases": aliases},
                        term_id=tid, evidence_ids=evs)
            return f"alias {alias!r} -> {tid}"

        if name == "add_term":
            term = copy.deepcopy(op["term"])
            term.setdefault("term_id", self.next_term_id())
            term.setdefault("aliases", [])
            term.setdefault("evidence_ids", [])
            term["status"] = "collected"
            term["status_reason"] = term.get("status_reason", "")
            term["first_seen_version"] = self.version
            term["last_updated_version"] = self.version
            for eid in op.get("evidence_ids") or []:
                if eid not in term["evidence_ids"]:
                    term["evidence_ids"].append(eid)
            self.docs["terms"]["terms"].append(term)
            self.record("add", reason, before=None, after={k: term.get(k) for k in ("term_id", "zh", "en", "definition")},
                        term_id=term["term_id"], evidence_ids=term.get("evidence_ids") or [])
            return f"added term {term['term_id']}"

        if name == "add_evidence":
            e = copy.deepcopy(op["evidence"])
            e.setdefault("evidence_id", self.next_evidence_id())
            self.docs["evidence"]["evidence"].append(e)
            loc, t = self.find(e["term_id"])
            if t and e["evidence_id"] not in t.setdefault("evidence_ids", []):
                t["evidence_ids"].append(e["evidence_id"])
            self.record("evidence_add", reason, before=None,
                        after={k: e.get(k) for k in ("evidence_id", "term_id", "source_id", "quote", "locator", "support_type")},
                        term_id=e["term_id"], evidence_ids=[e["evidence_id"]])
            return f"added evidence {e['evidence_id']}"

        if name == "merge_source":
            src_id, dst_id = op["from"], op["into"]
            src, dst = find_source(self.docs, src_id), find_source(self.docs, dst_id)
            if not src or not dst:
                raise ValueError(f"merge_source: missing source ({src_id} or {dst_id})")
            before = {"source_id": src_id, "url": src.get("url"), "excerpt_ids": [e.get("excerpt_id") for e in src.get("excerpts") or []]}
            # re-point evidence
            for e in self.docs["evidence"]["evidence"]:
                if e.get("source_id") == src_id:
                    e["source_id"] = dst_id
            # merge alt urls
            alts = dst.setdefault("alt_urls", [])
            for u in [src.get("url")] + list(src.get("alt_urls") or []):
                if u and u != dst.get("url") and u not in alts:
                    alts.append(u)
            # merge excerpts, renumber conflicts (excerpt ids are globally unique)
            existing = {e.get("excerpt_id"): e for e in dst.get("excerpts") or []}
            global_ids = set()
            for s2 in self.docs["sources"]["sources"]:
                if s2.get("source_id") == src_id:
                    continue
                for e2 in s2.get("excerpts") or []:
                    global_ids.add(e2.get("excerpt_id"))
            mapping = {}
            for e in src.get("excerpts") or []:
                eid = e.get("excerpt_id")
                new = copy.deepcopy(e)
                if eid in existing or eid in global_ids:
                    nums = [int(m.group(1)) for g in global_ids for m in [re.search(r"(\d+)$", str(g))] if m]
                    nums += [int(m.group(1)) for g in existing for m in [re.search(r"(\d+)$", str(g))] if m]
                    n = (max(nums) if nums else 0) + 1
                    while f"EX-{n:02d}" in existing or f"EX-{n:02d}" in global_ids:
                        n += 1
                    new["excerpt_id"] = f"EX-{n:02d}"
                    existing[new["excerpt_id"]] = new
                    global_ids.add(new["excerpt_id"])
                    dst["excerpts"].append(new)
                else:
                    existing[eid] = new
                    global_ids.add(eid)
                    dst["excerpts"].append(new)
                mapping[eid] = new["excerpt_id"]
            # map evidence excerpt ids that pointed to renumbered excerpts
            for e in self.docs["evidence"]["evidence"]:
                if e.get("source_id") == dst_id and e.get("excerpt_id") in mapping and mapping[e["excerpt_id"]] != e["excerpt_id"]:
                    e["excerpt_id"] = mapping[e["excerpt_id"]]
            self.docs["sources"]["sources"][:] = [s for s in self.docs["sources"]["sources"] if s.get("source_id") != src_id]
            self.record("source_merge", reason, before=before,
                        after={"into": dst_id, "alt_urls": alts, "excerpt_ids": [e.get("excerpt_id") for e in dst.get("excerpts") or []]},
                        related=[src_id], evidence_ids=evs)
            return f"merged source {src_id} -> {dst_id}"

        if name == "set_source_field":
            sid = op["source_id"]
            s = find_source(self.docs, sid)
            if not s:
                raise ValueError(f"set_source_field: unknown source {sid}")
            field = op["field"]
            before = {field: s.get(field)}
            s[field] = op["value"]
            self.record("source_modify", reason, before=before, after={field: op["value"]},
                        evidence_ids=evs)
            return f"set {sid}.{field}"

        if name == "to_pending":
            tid = op["term_id"]
            loc, t = self.find(tid)
            if not t:
                raise ValueError(f"to_pending: unknown term {tid}")
            if loc == "pending":
                return f"{tid} already pending"
            before = {"container": "terms", "status": t.get("status")}
            self.docs["terms"]["terms"][:] = [x for x in self.docs["terms"]["terms"] if x.get("term_id") != tid]
            t["status"] = "pending"
            t["status_reason"] = op.get("status_reason") or "insufficient evidence"
            self.docs["pending"]["terms"].append(t)
            self.record("pending", reason, before=before,
                        after={"container": "pending", "status": "pending", "status_reason": t["status_reason"]},
                        term_id=tid, evidence_ids=evs)
            return f"moved {tid} to pending"

        if name == "drop_term":
            tid = op["term_id"]
            loc, t = self.find(tid)
            if not t:
                raise ValueError(f"drop_term: unknown term {tid}")
            before = {"term_id": tid, "zh": t.get("zh"), "en": t.get("en")}
            for container in ("terms", "pending"):
                self.docs[container]["terms"][:] = [x for x in self.docs[container]["terms"] if x.get("term_id") != tid]
            self.record("drop", reason, before=before, after=None, term_id=tid, evidence_ids=evs)
            return f"dropped {tid}"

        raise ValueError(f"unknown op {name!r}")

    def finish(self, note=""):
        now = utcnow()
        for key in ("terms", "pending", "sources", "evidence", "changes", "runlog"):
            if self.docs.get(key) is not None:
                self.docs[key]["library_version"] = self.version
                self.docs[key]["updated_at"] = now
        return self.docs


def _same_text(a, *others):
    an = norm_en(a) if _looks_ascii(a) else norm_zh(a)
    for o in others:
        if not o:
            continue
        on = norm_en(o) if _looks_ascii(o) else norm_zh(o)
        if an == on:
            return True
    return False


# ------------------------------------------------------------------- summary
def build_summary(docs: dict, case_id: str = "", mode: str = "", notes: str = "") -> str:
    stats = validate_library(docs)["stats"]
    terms = docs["terms"].get("terms") or []
    pending = docs["pending"].get("terms") or []
    changes = docs["changes"].get("changes") or []
    sources = docs["sources"].get("sources") or []
    ev = docs["evidence"].get("evidence") or []
    lines = [
        f"# 术语库运行摘要{'｜' + case_id if case_id else ''}",
        "",
        f"- 库标识：`{docs['terms'].get('library_id')}` · 版本：`{docs['terms'].get('library_version')}`",
        f"- 领域/子方向：{docs['terms'].get('domain')} · {docs['terms'].get('subfield')}",
        f"- 模式：{mode or 'build'} · 生成时间（UTC）：{utcnow()}",
        f"- 收录（collected）：{stats.get('collected', 0)} 条；待补证（pending）：{stats.get('pending', 0)} 条；"
        f"来源 {stats.get('sources', 0)} 个；原文摘录 {stats.get('excerpts', 0)} 条；证据 {stats.get('evidence', 0)} 条；变更 {stats.get('changes', 0)} 条",
        "",
        "## 收录术语",
        "",
        "| ID | 中文 | English | 子方向 | 证据数 |",
        "|---|---|---|---|---|",
    ]
    for t in terms:
        lines.append(f"| {t.get('term_id')} | {t.get('zh')} | {t.get('en')} | {t.get('subfield')} | {len(t.get('evidence_ids') or [])} |")
    lines += ["", "## 待补证", ""]
    if pending:
        lines += ["| ID | 中文 | English | 补证原因 |", "|---|---|---|---|"]
        for t in pending:
            lines.append(f"| {t.get('term_id')} | {t.get('zh')} | {t.get('en')} | {t.get('status_reason')} |")
    else:
        lines.append("（空）")
    lines += ["", "## 关键修订", ""]
    if changes:
        for c in changes:
            lines.append(f"- `{c.get('change_id')}` {c.get('type')} · {c.get('term_id') or ''} · {c.get('reason')}")
    else:
        lines.append("（建新表，无修订）")
    lines += ["", "## 来源与阅读范围", ""]
    for s in sources:
        lines.append(f"- `{s.get('source_id')}` {s.get('title')} — access={s.get('access')}；{s.get('reading_scope')}")
    lines += ["", "## 证据概览", ""]
    for e in ev:
        lines.append(f"- `{e.get('evidence_id')}` [{e.get('support_type')}] {e.get('term_id')} ← {e.get('source_id')}/{e.get('excerpt_id')}：{e.get('quote')[:90]}{'…' if len(e.get('quote') or '') > 90 else ''}")
    lines += ["", "## 未完成/限制", ""]
    lines.append("- 离线材料范围内完成；未进行联网检索，未声称已读未取得的全文。")
    nop = [t['term_id'] for t in pending]
    if nop:
        lines.append(f"- 待补证：{', '.join(nop)}（原因见上表，未以推测补齐）。")
    if notes:
        lines += ["", notes.strip()]
    lines += ["", "说明：`status=collected` 表示整理者收录，不等于第三方评审通过；结构校验通过也不等于学术核验通过。", ""]
    return "\n".join(lines)
