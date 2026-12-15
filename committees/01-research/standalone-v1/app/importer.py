"""Reads the CCJE Research Repository workbook and returns clean records.

Cleaning done here (the spreadsheet itself is never modified):
  * blank template rows are dropped
  * stray spaces / line breaks inside titles and text are collapsed
  * several names packed in one cell become a proper list; ALL-CAPS names are title-cased
  * Research IDs are upper-cased ("Crim-2-2526" -> "CRIM-2-2526")
  * dates become ISO dates; checkbox columns become true/false
  * placeholder zeros in the student 'Indexing' column are removed
"""
import datetime as dt
import re
import openpyxl

NAME_TEXT_FIELDS = {"adviser_mentor", "research_adviser", "research_adviser_mentor", "colloquium_teacher",
                    "colloquium_adviser", "project_leader"}

from .schema import (KINDS, EXTRA_FIELDS, LABEL_OVERRIDES, PEOPLE_FIELDS, NUMBER_FIELDS,
                     DROP_FIELDS, field_type, slug)


def _clean_text(v):
    if v is None or isinstance(v, bool):
        return None  # a stray TRUE/FALSE in a text column is a checkbox leftover, not data
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).replace("\r", "\n")
    s = re.sub(r"[ \t ]+", " ", s)
    s = re.sub(r"\s*\n\s*", " ", s).strip()
    s = s.strip('"').strip("“”").strip()
    return s or None


def _split_people(v):
    if v is None:
        return []
    parts = re.split(r"[\n\r;]+", str(v))
    out = []
    for p in parts:
        p = re.sub(r"^\s*\d+\s*[.)]\s*", "", p)          # "1. Dr. X" -> "Dr. X"
        p = re.sub(r"[ \t ]+", " ", p).strip(" ,\t")
        if not p:
            continue
        if p.isupper():
            p = re.sub(r"\bEt Al\b", "et al", p.title())
        out.append(p)
    return out


def _to_date(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return v.date().isoformat() if isinstance(v, dt.datetime) else v.isoformat()
    return _clean_text(v)


def _to_number(v):
    if v is None or v == "":
        return None
    try:
        f = float(str(v).replace(",", ""))
        return int(f) if f.is_integer() else f
    except ValueError:
        return _clean_text(v)


def _to_bool(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    return str(v).strip().lower() in ("true", "yes", "1", "checked")


def _find_sheet(wb, prefix):
    for ws in wb.worksheets:
        if ws.title.strip().upper().startswith(prefix.upper()):
            return ws
    return None


def read_workbook(path):
    """Returns (schema, records).  schema[kind] = {label, fields, ...}; records[kind] = [dict, ...]."""
    wb = openpyxl.load_workbook(path, data_only=True)
    schema, records = {}, {}
    for kind, cfg in KINDS.items():
        ws = _find_sheet(wb, cfg["sheet"])
        if ws is None:
            continue
        rows = list(ws.iter_rows(values_only=True))
        header = [h for h in rows[0]]
        max_cols = cfg.get("max_cols", len(header))
        cols = []  # (index, key, label, type)
        seen = set()
        for i, h in enumerate(header[:max_cols]):
            if h is None or str(h).strip() == "":
                continue
            label = LABEL_OVERRIDES.get(str(h).strip(), str(h).strip())
            key = slug(str(h))
            if key in DROP_FIELDS or key in seen:
                continue
            seen.add(key)
            cols.append((i, key, label, field_type(key, str(h))))
        fields = [{"key": k, "label": l, "type": t} for _, k, l, t in cols]
        for k, l, t in EXTRA_FIELDS.get(kind, []):
            fields.append({"key": k, "label": l, "type": t})
        schema[kind] = {"label": cfg["label"], "fields": fields, "title_key": cfg["title"]}

        recs = []
        for r in rows[1:]:
            rec = {}
            for i, key, label, typ in cols:
                v = r[i] if i < len(r) else None
                if typ == "people":
                    rec[key] = _split_people(v)
                elif typ == "boolean":
                    rec[key] = _to_bool(v)
                elif typ == "date":
                    rec[key] = _to_date(v)
                elif typ == "number":
                    rec[key] = _to_number(v)
                else:
                    rec[key] = _clean_text(v)
                    if key in NAME_TEXT_FIELDS and rec[key] and rec[key].isupper():
                        rec[key] = rec[key].title()
            for k, _, _ in EXTRA_FIELDS.get(kind, []):
                rec[k] = None
            if not rec.get(cfg["required"]):
                continue
            if "research_id" in rec and rec["research_id"]:
                rec["research_id"] = rec["research_id"].upper()
            recs.append(rec)
        records[kind] = recs
    return schema, records
