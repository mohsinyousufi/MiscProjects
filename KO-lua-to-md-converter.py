"""
A script to convert your KO Reader highlights and notes to markdown format for Obsidian (or any other md uses)!

The script scans the subfolders for .lua files from KO Reader and outputs them as unique markdown files. 
Point the KO_PATH to the folder where your books/epubs are, and it should automatically scan for all .lua files with the subfolders
Point the OBSID_PATH to where you want to store these .md files
In case of any conflict with existing .md files, it will create a new copy
To change the formatting of the output .md file, edit the to_markdown function

modified the script from: https://github.com/piepdesign/KOReader-to-Obsidian 
"""


import argparse
import re
from pathlib import Path
from datetime import datetime

KO_PATH = r"path"
OBSID_PATH = r"path"


def parse_lua(content: str):
    annotations = []
    for block in re.findall(r'\[\d+\]\s*=\s*\{([\s\S]*?)\},', content, re.DOTALL):
        entry = {}
        for k, v in re.findall(r'\["(.*?)"\]\s*=\s*"(.*?)"', block, re.DOTALL):
            entry[k] = v
        p = re.search(r'\["pageno"\]\s*=\s*(\d+)', block)
        if p:
            entry['pageno'] = int(p.group(1))
        annotations.append(entry)

    title = (re.search(r'\["title"\]\s*=\s*"([^"]+)"', content) or [None]).group(1) if re.search(r'\["title"\]\s*=\s*"([^"]+)"', content) else None
    authors_raw = (re.search(r'\["authors"\]\s*=\s*"([\s\S]*?)"', content) or [None]).group(1) if re.search(r'\["authors"\]\s*=\s*"([\s\S]*?)"', content) else None
    pages_m = re.search(r'\["stats"\]\s*=\s*\{[^}]*?\["pages"\]\s*=\s*(\d+)', content, re.DOTALL)
    pages = int(pages_m.group(1)) if pages_m else 0
    status_m = re.search(r'\["summary"\]\s*=\s*\{[^}]*?\["status"\]\s*=\s*"([^"]+)"', content, re.DOTALL)
    status = status_m.group(1) if status_m else "unknown"

    return {
        "title": title,
        "authors_raw": authors_raw,
        "pages": pages,
        "status": status,
        "entries": annotations
    }

def percent(page, total):
    return f"{(page/total*100):.2f}%" if page and total else ""

def format_datetime(s):
    try:
        dt = datetime.fromisoformat(s)
    except Exception:
        try:
            dt = datetime.fromtimestamp(int(s))
        except Exception:
            return "unknown time"
    return f"[[{dt:%Y-%m-%d}]] ({dt:%H:%M})"

def smart_split_authors(raw):
    if not raw:
        return ["Unknown"]
    parts = [p.strip() for p in raw.split(",")]
    authors = []
    buf = ""
    for i, p in enumerate(parts):
        buf = f"{buf}, {p}" if buf else p
        left_words = len(buf.split())
        right_words = len(parts[i+1].split()) if i+1 < len(parts) else 0
        if left_words > 1 and right_words > 1:
            authors.append(buf)
            buf = ""
    if buf:
        authors.append(buf)
    return authors

def to_markdown(data):
    authors = smart_split_authors(data.get("authors_raw"))
    out = []
    out.append("---")
    out.append(f"title: {data.get('title') or 'Untitled'}")
    if len(authors) > 1:
        out.append("author:")
        out += [f"  - {a}" for a in authors]
    else:
        out.append(f"author: {authors[0]}")
    out.append(f"pages: {data.get('pages',0)}")
    out.append(f"status: {data.get('status','unknown')}")
    out.append("---")

    last_chapter = None
    for e in data.get("entries", []):
        if not e.get("text"):
            continue

        chapter = e.get("chapter")
        if chapter:
            chapter = chapter.strip()
        # Only emit chapter heading when it changes
        if chapter and chapter != last_chapter:
            out.append("")
            out.append(f"## {chapter}")
            last_chapter = chapter

        # Highlight / note text
        out.append("")
        out.append(e.get("text", ""))

        # Append compact/smaller details after the text
        timef = format_datetime(e.get("datetime")) if e.get("datetime") else "unknown time"
        pageno = e.get("pageno")
        page_display = pageno if pageno is not None else "?"
        details = f"Page: {page_display} ({percent(pageno, data.get('pages'))}) @ {timef}"
        out.append(f"<small>_{details}_</small>")

    return "\n".join(out)

    
def unique_dest(path: Path):
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    parent = path.parent
    i = 1
    while True:
        candidate = parent / f"{stem} ({i}){suffix}"
        if not candidate.exists():
            return candidate
        i += 1

def find_lua_files(path: Path):
    if path.is_file() and path.suffix.lower() == ".lua":
        return [path]
    if path.is_dir():
        return [p for p in path.rglob("*.lua")]
    return []

def convert_file(src: Path, out_dir: Path):
    try:
        content = src.read_text(encoding="utf-8")
    except Exception as e:
        print(f"❌ Failed reading {src}: {e}")
        return
    parsed = parse_lua(content)
    if not parsed.get("title"):
        parsed["title"] = src.stem
    if not parsed.get("authors_raw"):
        parsed["authors_raw"] = "Unknown"
    md = to_markdown(parsed)
    safe = re.sub(r'[\\/:"*?<>|]+', "_", parsed["title"]).strip() or "Untitled"
    dest = unique_dest(out_dir / f"{safe}.md")
    dest.write_text(md, encoding="utf-8")
    print(f"✅ Saved: {dest.name}")


def main():
    ap = argparse.ArgumentParser(description="KOReader .lua → Markdown")
    ap.add_argument("input", nargs="?", help="input file or directory", default=KO_PATH) // UPDATE 
    ap.add_argument("output", nargs="?", help="output directory", default=OBSID_PATH) // UPDATE
    ap.add_argument("--input", dest="input_flag", help="--input path", default=None)
    ap.add_argument("--output", dest="output_flag", help="--output path", default=None)
    args = ap.parse_args()

    input_path = Path(args.input_flag or args.input).expanduser()
    output_path = Path(args.output_flag or args.output).expanduser()

    print("🟡 KOReader Lua Notes → Markdown")
    print("📂 Input Dir:", input_path.resolve())
    print("📄 Output Dir:", output_path.resolve())
    print("───────────────────────────────────────────")

    if not input_path.exists():
        print("❌ Input path does not exist:", input_path)
        return
    output_path.mkdir(parents=True, exist_ok=True)

    lua_files = find_lua_files(input_path)
    if not lua_files:
        print("⚠️ No .lua files found in input path (including subfolders).")
        return

    print("🔍 Found .lua files:", len(lua_files))
    for f in lua_files:
        print("📝 Converting:", f)
        convert_file(f, output_path)
    print("✅ All done.")

if __name__ == "__main__":
    main()
