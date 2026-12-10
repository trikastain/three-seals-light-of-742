#!/usr/bin/env python3
"""Parse Jianghu_Tiga_Meterai_Lengkap.md into js/data.js for the web game."""
import json
import re
import os
import sys
import html

DEFAULT_SRC = os.path.join(os.path.dirname(__file__), '..', '..', 'Three-Meterai', 'Jianghu_Tiga_Meterai_Lengkap (1).md')
SRC = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC
OUT = os.path.join(os.path.dirname(__file__), "..", "js", "data.js")


def clean(s):
    s = html.unescape(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def cells(row):
    # split a markdown table row, keeping escaped pipes intact if any
    parts = row.strip().strip("|").split("|")
    return [clean(p) for p in parts]


def table_after(lines, start, header_snippet, max_rows=200):
    """Return list of row cell-lists from the first table whose header contains snippet."""
    for i in range(start, min(len(lines), start + 400)):
        if header_snippet.lower() in lines[i].lower():
            j = i + 1
            if j < len(lines) and set(lines[j].replace("|", "").replace("-", "").strip()) == set():
                j += 1  # separator
            rows = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(cells(lines[j]))
                j += 1
            return rows
    return []


def parse_sects(lines):
    sects = []
    cur = None
    fields = {}
    for line in lines:
        m = re.match(r"^#### (SK\d\d)\s+—\s+(.*?)\s+·\s*(putih|abu-abu|hitam)\s*$", line)
        if m:
            if cur:
                sects.append((cur, fields))
            cur = m.group(2)
            fields = {"code": m.group(1), "type": m.group(3)}
            continue
        if cur and re.match(r"^-\s+\*\*", line):
            fm = re.match(r"^-\s+\*\*(.*?):\*\*\s*(.*)$", line)
            if fm:
                val = clean(fm.group(2))
                key = fm.group(1).strip().lower()
                if key == "letak":
                    m = re.search(r"\*\*(?:Ketua[^:]*|Tetua[^:]*|Rektor|Pemimpin|Pendiri[^:]*):\*\*", val)
                    if m:
                        fields["letak"] = clean(val[:m.start()])
                        fields["leader"] = clean(val[m.end():])
                    else:
                        fields["letak"] = val
                elif re.search(r"ketua|rektor|pemimpin|pendiri", key):
                    fields["leader"] = clean(re.sub(r"^\*\*.*?:\*\*\s*", "", val))
                else:
                    fields[key] = val
    if cur:
        sects.append((cur, fields))
    out = []
    for name, f in sects:
        out.append({
            "code": f.get("code", ""),
            "name": name,
            "type": f.get("type", ""),
            "location": f.get("letak", ""),
            "leader": f.get("leader", ""),
            "history": f.get("sejarah", ""),
            "teachings": f.get("ajaran dan ekonomi", ""),
            "conflict": f.get("konflik", ""),
        })
    return out


def parse_weapons(lines):
    start = next(i for i, l in enumerate(lines) if l.startswith("### 15.1"))
    rows = table_after(lines, start, "Pemakai khas")
    out = []
    for r in rows:
        if len(r) < 5 or not re.match(r"^SJT\d\d$", r[0]):
            continue
        out.append({
            "code": r[0],
            "name": clean(r[1].replace("**", "")),
            "user": r[2],
            "strength": r[3],
            "weakness": r[4],
        })
    return out


def parse_heroes(lines):
    start = next(i for i, l in enumerate(lines) if l.startswith("### 21.1"))
    rows = table_after(lines, start, "Citra dan perbuatan besar")
    # 21.2 has different header; collect both ranges separately
    start2 = next(i for i, l in enumerate(lines) if l.startswith("### 21.2"))
    rows2 = table_after(lines, start2, "Citra, tujuan, dan keahlian")
    out = []

    def add(rows):
        for r in rows:
            mcode = re.match(r"^\**\s*(H\d\d)\s*\**$", r[0])
            if len(r) < 4 or not mcode:
                continue
            head = r[1]
            m = re.match(r"^\*\*(.*?)\*\*,\s*(.*?);\s*(.*)$", head, re.S)
            if m:
                name, title, life = m.group(1), m.group(2), m.group(3)
            else:
                name, title, life = head, "", ""
            out.append({
                "code": mcode.group(1),
                "name": clean(name),
                "title": clean(title),
                "life": clean(life),
                "image": r[2],
                "dark": r[3],
            })

    add(rows)
    add(rows2)
    return out


def parse_secrets(lines):
    start = next(i for i, l in enumerate(lines) if l.startswith("### 23.3"))
    rows = table_after(lines, start, "Cara menemukan tanpa jalan pintas")
    out = []
    for r in rows:
        if len(r) < 4:
            continue
        m = re.match(r"^(\d+)\.\s*(.*)$", r[0])
        if not m:
            continue
        out.append({
            "num": int(m.group(1)),
            "title": clean(m.group(2)),
            "belief": r[1],
            "canon": r[2],
            "find": r[3],
        })
    return out


def parse_wars(lines):
    start = next(i for i, l in enumerate(lines) if l.startswith("### 10.3"))
    rows = table_after(lines, start, "Tokoh serta peristiwa penentu")
    out = []
    for r in rows:
        if len(r) < 4:
            continue
        m = re.match(r"^\*\*(\d+)\.\s*(.*?);\s*(.*?)\*\*$", r[0], re.S)
        if not m:
            continue
        out.append({
            "num": int(m.group(1)),
            "title": clean(m.group(2)),
            "time": clean(m.group(3)),
            "cause": r[1],
            "figures": r[2],
            "result": r[3],
        })
    return out


def main():
    lines = open(SRC, encoding="utf-8").read().split("\n")
    data = {
        "source": "Jianghu_Tiga_Meterai_Lengkap.md",
        "sects": parse_sects(lines),
        "weapons": parse_weapons(lines),
        "heroes": parse_heroes(lines),
        "secrets": parse_secrets(lines),
        "wars": parse_wars(lines),
    }
    # strip empties
    for k in ("sects", "weapons", "heroes", "secrets", "wars"):
        data[k] = [x for x in data[k] if any(x.values())]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/parse_data.py from the Three-Meterai source document.\n")
        f.write("window.TM_DATA = ")
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write(";\n")
    print({k: len(v) for k, v in data.items() if isinstance(v, list)})
    print("sample sect:", json.dumps(data["sects"][0], ensure_ascii=False)[:400])
    print("sample hero:", json.dumps(data["heroes"][0], ensure_ascii=False)[:300])


if __name__ == "__main__":
    main()
