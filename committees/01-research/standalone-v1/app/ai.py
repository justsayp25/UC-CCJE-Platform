"""Local AI: finds the relevant records, then asks a model running in Ollama on this computer.

Nothing here talks to the internet. The Ollama address must be localhost; anything else is refused.
"""
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from . import db
from .schema import PERSON_FIELDS, count_people, person_key, split_people

DEFAULT_MODEL = "gemma3:4b"
CONFIG_PATH = os.path.join(db.DATA_DIR, "ai.json")

STOP = set("""a an and are as at be by for from has have in is it its of on or that the this to was were with
what which who whom how many much list show give me all about any does do did there their they them
research researches study studies paper papers ang ng sa mga na""".split())

SEARCH_FIELDS = ["full_research_title", "title", "abstract", "research_interest", "lead_researcher", "co_researchers",
                 "student_researchers", "full_name", "adviser_mentor", "research_adviser", "research_adviser_mentor",
                 "colloquium_teacher", "colloquium_adviser", "panel_members", "program", "academic_year", "trimester",
                 "research_status", "research_type", "nature_of_research", "research_agenda_area", "sdg_alignment",
                 "publication_status", "conference_name", "role_in_research", "research_id", "remarks", "task", "notes",
                 "training_title", "organizer"]
ADVISER_FIELDS = ["adviser_mentor", "research_adviser", "research_adviser_mentor", "lead_researcher", "full_name",
                  "project_leader"]
KIND_LABEL = {"student": "Student research", "faculty": "Faculty research", "schedule": "Defense schedule",
              "committee": "Committee task", "training": "Faculty training", "grants": "Grant"}


# ---------- config ----------
def config():
    cfg = {"url": "http://127.0.0.1:11434", "model": DEFAULT_MODEL}
    try:
        with open(CONFIG_PATH) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    cfg["url"] = os.environ.get("OLLAMA_URL", cfg["url"]).rstrip("/")
    cfg["model"] = os.environ.get("CCJE_AI_MODEL", cfg["model"])
    host = urllib.parse.urlparse(cfg["url"]).hostname
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("For privacy the AI must run on this computer (Ollama address must be localhost).")
    return cfg


def save_model(model):
    cfg = {}
    try:
        with open(CONFIG_PATH) as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        pass
    cfg["model"] = model
    os.makedirs(db.DATA_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f)


def status():
    try:
        cfg = config()
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    try:
        with urllib.request.urlopen(cfg["url"] + "/api/tags", timeout=3) as r:
            models = [m["name"] for m in json.load(r).get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        return {"ok": False, "model": cfg["model"], "models": [],
                "error": "Ollama is not running on this computer. Install it from ollama.com and open it."}
    have = cfg["model"] in models or f"{cfg['model']}:latest" in models
    return {"ok": have, "model": cfg["model"], "models": models,
            "error": None if have else f"Model '{cfg['model']}' is not downloaded. Run: ollama pull {cfg['model']}"}


# ---------- retrieval (plain TF-IDF, no extra downloads) ----------
def _tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()) if t not in STOP and len(t) > 1]


def _text(rec):
    parts = []
    for k in SEARCH_FIELDS:
        v = rec.get(k)
        if isinstance(v, list):
            v = ", ".join(v)
        if v:
            parts.append(str(v))
    return " | ".join(parts)


def load_all(con):
    out, by_title = [], {}
    for row in con.execute("SELECT id, kind, data FROM records WHERE deleted=0"):
        rec = json.loads(row["data"])
        item = {"id": row["id"], "kind": row["kind"], "rec": rec}
        # The faculty sheet repeats a shared study once per faculty member: merge those into one item.
        t = (rec.get("full_research_title") or "").strip().lower()
        if row["kind"] == "faculty" and t:
            if t in by_title:
                by_title[t]["rec"].setdefault("_faculty", []).append(rec.get("full_name"))
                continue
            rec["_faculty"] = [rec.get("full_name")]
            by_title[t] = item
        item["people"] = {person_key(n) for f in PERSON_FIELDS for n in split_people(rec.get(f))} - {None}
        item["advisers"] = {person_key(n) for f in ADVISER_FIELDS for n in split_people(rec.get(f))} - {None}
        out.append(item)
    for item in by_title.values():
        item["people"] |= {person_key(n) for n in item["rec"]["_faculty"] if n} - {None}
        item["advisers"] |= {person_key(n) for n in item["rec"]["_faculty"] if n} - {None}
    return out


def _people_in_question(items, question):
    """Records naming a person mentioned in the question (by full name, or by an uncommon surname)."""
    q = set(re.findall(r"[a-zñ]+(?:-[a-zñ]+)*", question.lower()))
    keys = set().union(*(i["people"] for i in items)) if items else set()
    hits = set()
    for k in keys:
        parts = k.split()
        if len(parts) == 2 and parts[1] in q and len(parts[1]) > 3 and parts[1] not in STOP:
            hits.add(k)
    # if any full-name match exists, drop surname-only matches with a different first name
    full = {k for k in hits if k.split()[0] in q}
    return full or hits


def search(items, question, k=10):
    people = _people_in_question(items, question)
    if people:
        order = {"student": 0, "faculty": 1, "schedule": 2}
        # records where they are adviser/author come before ones where they're only teacher or panel
        named = sorted((i for i in items if i["people"] & people),
                       key=lambda i: (not (i["advisers"] & people), order.get(i["kind"], 3)))[:20]
        rest = [i for i in _search_text(items, question, k) if i not in named]
        return (named + rest)[:max(k, len(named))]
    return _search_text(items, question, k)


def _search_text(items, question, k=10):
    docs = [Counter(_tokens(_text(i["rec"]))) for i in items]
    n = len(docs)
    df = Counter(t for d in docs for t in d)
    q = _tokens(question)
    if not q:
        return []
    scored = []
    for item, d in zip(items, docs):
        if not d:
            continue
        s = 0.0
        for t in set(q):
            # exact token match, plus prefix match so "forensic" finds "forensics"
            tf = d.get(t, 0) + 0.5 * sum(c for w, c in d.items() if w != t and len(t) > 3 and w.startswith(t))
            if tf:
                s += (1 + math.log(tf)) * math.log(1 + n / (1 + df.get(t, 0)))
        if s > 0:
            title = (item["rec"].get("full_research_title") or item["rec"].get("title") or "").lower()
            s += 0.5 * sum(1 for t in set(q) if t in title)  # titles matter most
            scored.append((s / math.sqrt(1 + 0.02 * sum(d.values())), item))
    scored.sort(key=lambda x: -x[0])
    return [i for _, i in scored[:k]]


def _describe(item, n):
    rec, kind = item["rec"], item["kind"]
    lines = [f"[{n}] {KIND_LABEL.get(kind, kind)}"]
    if rec.get("_faculty") and len(rec["_faculty"]) > 1:
        lines.append(f"  faculty involved: {'; '.join(rec['_faculty'])}")
    for k in ["research_id", "full_research_title", "title", "full_name", "task", "training_title", "program",
              "academic_year", "trimester", "research_type", "nature_of_research", "research_status",
              "lead_researcher", "co_researchers", "student_researchers", "role_in_research", "adviser_mentor",
              "research_adviser", "research_adviser_mentor", "colloquium_teacher", "colloquium_adviser",
              "panel_members", "date", "room_and_schedule", "research_agenda_area", "sdg_alignment",
              "publication_status", "conference_name", "status", "priority", "deliverable", "notes", "abstract"]:
        v = rec.get(k)
        if isinstance(v, list):
            v = ", ".join(v[:12]) + (f" (+{len(v) - 12} more)" if len(v) > 12 else "")
        if v not in (None, "", []):
            lines.append(f"  {k.replace('_', ' ')}: {str(v)[:1500]}")
    if kind in ("student", "faculty") and rec.get("full_research_title") and not rec.get("abstract"):
        lines.append("  (no abstract on file: only the title and details above are known)")
    return "\n".join(lines)


def facts(items):
    """Exact counts computed in code, so the model doesn't have to count."""
    stu = [i["rec"] for i in items if i["kind"] == "student"]
    fac = [i["rec"] for i in items if i["kind"] == "faculty" and i["rec"].get("full_research_title")]  # merged: one per study

    def c(rows, key):
        return ", ".join(f"{k or 'not set'}: {v}" for k, v in Counter(r.get(key) for r in rows).most_common())
    return "\n".join([
        f"Student research records: {len(stu)}",
        f"  by academic year: {c(stu, 'academic_year')}",
        f"  by program: {c(stu, 'program')}",
        f"  by status: {c(stu, 'research_status')}",
        f"  by type: {c(stu, 'research_type')}",
        f"  by adviser (spelling variants merged): " + ", ".join(f"{r['label']}: {r['count']}" for r in count_people(r.get('adviser_mentor') for r in stu)),
        f"Faculty research studies: {len(fac)} (shared studies counted once)",
        f"  by program: {c(fac, 'program')}",
        f"  by status: {c(fac, 'research_status')}",
        f"Defense schedule entries: {sum(1 for i in items if i['kind'] == 'schedule')}",
        f"Committee tasks: {sum(1 for i in items if i['kind'] == 'committee')}",
    ])


VAGUE = {"summarize", "summarise", "summary", "explain", "describe", "tell", "info", "information", "details",
         "more", "this", "that", "them", "those", "these", "one", "thing", "stuff", "something", "anything", "show"}
EXAMPLES = ["What is the student research mostly about?", "Which studies are about forensic science?",
            "What faculty research is completed?"]


def clarify(items, question, history=None):
    """Returns {'text', 'options'} when the question is too unclear to answer well, else None.
    Plain rules, no model needed, so it is instant and never makes things up."""
    q = set(re.findall(r"[a-zñ]+(?:-[a-zñ]+)*", question.lower()))
    # Two or more different people share the surname the user typed, and no first name was given.
    keys = set().union(*(i["people"] for i in items)) if items else set()
    by_surname = {}
    for k in keys:
        parts = k.split()
        if len(parts) == 2 and parts[1] in q and len(parts[1]) > 3 and parts[1] not in STOP:
            by_surname.setdefault(parts[1], set()).add(k)
    for sur, ks in by_surname.items():
        if len(ks) > 1 and not any(k.split()[0] in q for k in ks):
            opts = []
            for k in sorted(ks)[:6]:
                full = k.title()
                opts.append(re.sub(sur, full, question, count=1, flags=re.I))
            return {"text": f"More than one person is named {sur.title()}. Which one do you mean?",
                    "options": opts, "labels": [k.title() for k in sorted(ks)[:6]]}
    if history:
        return None
    toks = [t for t in _tokens(question) if t not in VAGUE]
    if not toks:
        return {"text": "I'm not sure which research you mean. Tell me a title, a person's name, or a topic, "
                        "or pick one of these:", "options": EXAMPLES, "labels": EXAMPLES}
    return None


SYSTEM = """You are the research assistant for the College of Criminal Justice Education (CCJE), University of the Cordilleras.
Answer ONLY from the RECORDS and FACTS given. Never use outside knowledge about these studies or people, and never guess.
- For counts and totals, use FACTS exactly.
- Cite the records you used like [1] or [2][5].
- If the records don't contain the answer, say so plainly and suggest what to search for instead.
- If a record has no abstract, say the summary is based on the title only.
- Be brief and plain. Use short bullet points for lists. No preamble."""


def build_messages(question, sources, all_items, history=None):
    ctx = "\n\n".join(_describe(s, n) for n, s in enumerate(sources, 1)) or "(no matching records found)"
    msgs = [{"role": "system", "content": SYSTEM}]
    for h in (history or [])[-4:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:2000]})
    msgs.append({"role": "user", "content": f"FACTS:\n{facts(all_items)}\n\nRECORDS:\n{ctx}\n\nQUESTION: {question}"})
    return msgs


def summary_messages(item):
    rec = item["rec"]
    has_abs = bool(rec.get("abstract"))
    task = ("Summarise this study in 3-5 plain sentences: the problem, the method, and the main output or finding."
            if has_abs else
            "There is no abstract. In 2-3 sentences, say what this study appears to be about based ONLY on its title "
            "and details. Start with: 'Based on the title only:'")
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"RECORDS:\n{_describe(item, 1)}\n\n{task}"}]


def stream_chat(messages):
    """Yields text chunks from Ollama. Raises RuntimeError with a readable message on failure."""
    cfg = config()
    body = json.dumps({"model": cfg["model"], "messages": messages, "stream": True,
                       "options": {"temperature": 0.2, "num_ctx": 8192}}).encode()
    req = urllib.request.Request(cfg["url"] + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(req, timeout=300)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="ignore")
        if "not found" in msg:
            raise RuntimeError(f"Model '{cfg['model']}' is not downloaded. Run: ollama pull {cfg['model']}")
        raise RuntimeError(f"Ollama error: {msg[:200]}")
    except (urllib.error.URLError, OSError):
        raise RuntimeError("Ollama is not running on this computer. Open the Ollama app and try again.")
    with resp:
        for line in resp:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("error"):
                raise RuntimeError(d["error"])
            chunk = (d.get("message") or {}).get("content", "")
            if chunk:
                yield chunk
            if d.get("done"):
                break
