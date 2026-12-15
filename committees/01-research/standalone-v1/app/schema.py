"""Describes the six record types and how spreadsheet columns map to fields."""
import re

# kind -> spreadsheet sheet name (prefix match), label, and the field that must be filled
# for a row to count as a real record (the workbook has ~1000 pre-formatted blank rows).
KINDS = {
    "student":   dict(sheet="STUDENT RESEARCH MASTER", label="Student research",   required="full_research_title", title="full_research_title"),
    "faculty":   dict(sheet="FACULTY RESEARCH MASTER", label="Faculty research",   required="full_name",           title="full_name"),
    "schedule":  dict(sheet="CRIM7-TOPIC OUTLINE",     label="Defense schedule",   required="research_id",          title="title"),
    "committee": dict(sheet="RESEARCH COMMITTEE",      label="Committee tasks",    required="task",                title="task", max_cols=9),
    "training":  dict(sheet="FACULTY RESEARCH TRAINING", label="Faculty training", required="training_title",      title="training_title"),
    "grants":    dict(sheet="RESEARCH GRANT",          label="Grants",             required="project_title",       title="project_title"),
}

# Columns shown in the list view for each kind.
LIST_COLUMNS = {
    "student":   ["research_id", "full_research_title", "lead_researcher", "program", "academic_year", "research_status", "adviser_mentor"],
    "faculty":   ["full_name", "program", "full_research_title", "role_in_research", "research_status", "academic_year"],
    "schedule":  ["research_id", "title", "student_researchers", "research_adviser", "date", "room_and_schedule"],
    "committee": ["task", "priority", "status", "academic_year", "end_date"],
    "training":  ["full_name", "training_title", "organizer", "date_completed", "number_of_hours"],
    "grants":    ["project_title", "project_leader", "funding_agency", "funding_amount", "status"],
}

# Fields we add on top of the spreadsheet (the AI phase needs an abstract to summarise).
EXTRA_FIELDS = {
    "student": [("abstract", "Abstract", "longtext")],
    "faculty": [("abstract", "Abstract", "longtext")],
}

KEY_OVERRIDES = {
    "full_name_last_name_first_name_mi": "full_name",
    "co_researcher_s": "co_researchers",
    "potential_for_publication_commercializat": "potential_for_publication_commercialization",
}
LABEL_OVERRIDES = {
    "Potential for Publication/Commercializat": "Potential for Publication/Commercialization",
    "Full Name (Last Name, First Name, MI)": "Full Name (Last, First, MI)",
}

PEOPLE_FIELDS = {"lead_researcher", "co_researchers", "student_researchers", "panel_members", "members"}
LONG_FIELDS = {"full_research_title", "title", "task", "remarks", "deliverable", "notes", "abstract",
               "research_interest", "training_title", "project_title"}
NUMBER_FIELDS = {"funding_amount", "number_of_hours", "cpd_units"}
DROP_FIELDS = {"indexing"}  # student sheet has 0.0 in every row: a template artefact
SUGGEST_FIELDS = {"academic_year", "trimester", "research_status", "research_type", "program",
                  "publication_status", "role_in_research", "priority", "status", "copyright_ip_status",
                  "platform", "section", "nature_of_research", "funding_source", "indexing"}

# What "complete" means for a research record (used by the Data quality tab).
QUALITY_FIELDS = {
    "student": ["lead_researcher", "research_status", "research_type", "research_agenda_area",
                "sdg_alignment", "abstract", "full_paper_link"],
    "faculty": ["research_status", "research_type", "research_agenda_area", "sdg_alignment",
                "abstract", "full_paper_link"],
}


def slug(header: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", header.strip().lower()).strip("_")
    return KEY_OVERRIDES.get(s, s)


def field_type(key: str, header: str) -> str:
    h = header.strip().lower()
    if key in PEOPLE_FIELDS:
        return "people"
    if key in LONG_FIELDS:
        return "longtext"
    if key in NUMBER_FIELDS:
        return "number"
    if h.endswith("?"):
        return "boolean"
    if "date" in h or h == "last updated":
        return "date"
    if "link" in h or key == "doi_link" or key == "certificate_link":
        return "link"
    return "text"


# ---------- people names ----------
# Lets "Dr. Debbie Karyle F. Arquero", "DR. DEBBIE KARYLE F. ARQUERO" and "Debbie Arquero" count as one person.
NAME_TITLES = {"dr", "mr", "ms", "mrs", "miss", "prof", "atty", "engr", "jssupt", "jsupt", "supt", "pcol", "pltcol",
               "pmaj", "pcpt", "sir", "maam", "fr", "sr"}
NAME_SUFFIXES = {"mscj", "phd", "ret", "jr", "iii", "ii", "iv", "edd", "mpa", "rcrim", "lpt", "dcrim", "mpsm", "msc", "ma"}
PERSON_FIELDS = ["adviser_mentor", "research_adviser", "research_adviser_mentor", "colloquium_teacher",
                 "colloquium_adviser", "panel_members", "lead_researcher", "co_researchers", "full_name",
                 "project_leader", "members"]


def _name_tokens(s):
    s = re.sub(r"\(.*?\)", " ", s)
    toks = [t for t in re.findall(r"[a-zñ]+(?:-[a-zñ]+)*", s.lower())]
    while toks and toks[0] in NAME_TITLES:
        toks.pop(0)
    return [t for t in toks if t not in NAME_SUFFIXES and len(t) > 1]


def split_people(value):
    """A cell like 'Dr. A/Ms. B' or a list -> individual names."""
    vals = value if isinstance(value, list) else [value]
    out = []
    for v in vals:
        if v:
            out += [p.strip() for p in re.split(r"\s*(?:/|&|;|\band\b)\s*", str(v)) if p.strip()]
    return out


def person_key(name):
    """'ABUAN, Placido III V.' -> 'placido abuan'; 'Dr. Nica Togana' -> 'nica togana'."""
    if "," in name:
        before, after = name.split(",", 1)
        a = _name_tokens(after)
        if a:
            b = _name_tokens(before)
            return f"{a[0]} {b[-1]}" if b else None
        name = before
    t = _name_tokens(name)
    if not t:
        return None
    return f"{t[0]} {t[-1]}" if len(t) > 1 else t[0]


def count_people(values):
    """Count advisers etc. with spelling variants merged. Returns [{'label', 'count'}]."""
    from collections import Counter, defaultdict
    counts, variants = Counter(), defaultdict(Counter)
    for v in values:
        names = split_people(v)
        if not names:
            counts["Not set"] += 1
            continue
        for n in names:
            k = person_key(n) or n.lower()
            counts[k] += 1
            variants[k][n] += 1
    out = []
    for k, c in counts.most_common():
        label = k if k == "Not set" else max(variants[k].items(), key=lambda kv: (kv[1], not kv[0].isupper(), len(kv[0])))[0]
        out.append({"label": label, "count": c})
    out.sort(key=lambda r: (r["label"] == "Not set", -r["count"]))
    return out
