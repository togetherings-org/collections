#!/usr/bin/env python3
"""Checks the items and lists, and makes index.json, the one file that a box reads.

    tools/build_index.py            write index.json
    tools/build_index.py --check    only check, and that index.json is up to date
    tools/build_index.py --files    also download each file, and check its size and SHA-256 (add names for only some)

docs/format.md says what goes in each file. Standard library only."""
import hashlib
import json
import os
import re
import sys
import tomllib
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORMAT = 1
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
KINDS = ("article", "audio", "book", "game", "lesson", "video", "website")
WHERE = ("file", "zim", "page", "kolibri")
TEXT = {"title": 120, "description": 300, "language": 12, "creator": 200, "license": 100, "source": 500}
KNOWN = {*TEXT, *WHERE, "kind", "publisher", "date", "license_url", "commercial", "copy", "tags", "identifiers"}
IDENTIFIERS = ("isbn", "doi", "gutenberg", "internet_archive")


class Problems(list):
    def about(self, name):
        return lambda text: self.append("%s: %s" % (name, text))


def load(folder, name):
    with open(os.path.join(folder, name), "rb") as f:
        return tomllib.load(f)


def names(root, folder):
    return sorted(n[:-5] for n in os.listdir(os.path.join(root, folder)) if n.endswith(".toml"))


def web(address):
    return isinstance(address, str) and re.fullmatch(r"https?://[^\s\"<>]+", address)


def check_item(item, name, items, say):
    if not NAME.fullmatch(name):
        say("its name can only have small letters, digits, and dashes")
    for key in item.keys() - KNOWN:
        say("'%s' isn't a field that we know" % key)
    for key, longest in TEXT.items():
        value = item.get(key)
        if key == "creator" and isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value):
            value = " ".join(value)         # more than one person
        if not isinstance(value, str) or not value.strip():
            say("needs a %s" % key)
        elif len(value) > longest:
            say("its %s is longer than %d letters" % (key, longest))
    if item.get("kind") not in KINDS:
        say("its kind must be one of: " + ", ".join(KINDS))
    if not web(item.get("source")):
        say("its source must be a web address")
    if "license_url" in item and not web(item["license_url"]):
        say("its license_url must be a web address")
    if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", str(item.get("date", "2000"))) or not isinstance(item.get("date", ""), str):
        say('its date must be like "2004", "2004-10", or "2004-10-05"')
    for key in ("commercial", "copy"):
        if not isinstance(item.get(key), bool):
            say("needs '%s', true or false" % key)
    for kind in item.get("identifiers", {}):
        if kind not in IDENTIFIERS:
            say("its identifiers can be: " + ", ".join(IDENTIFIERS))
    file, zim, page, kolibri = (item.get(k) for k in WHERE)
    if sum(1 for w in (zim, page, kolibri) if w) > 1 or not any((file, zim, page, kolibri)):
        say("needs one place: a [file], a [zim], a [page] of another item, or [kolibri]")
    if file:
        if not web(file.get("url")):
            say("its file needs a url")
        if not isinstance(file.get("size"), int) or file["size"] <= 0:
            say("its file needs a size in bytes")
        if not re.fullmatch(r"[0-9a-f]{64}", str(file.get("sha256"))):
            say("its file needs a sha256")
        if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*\.[A-Za-z0-9]+", file.get("name") or os.path.basename(file.get("url", ""))):
            say("its file needs a name, since its address doesn't end with one that a box can use")
    if zim and not re.fullmatch(r"[A-Za-z0-9._-]+", str(zim.get("name"))):
        say("its zim needs a name: the file's name, without its date")
    if zim and file and not re.fullmatch(re.escape(zim.get("name", "")) + r"_\d{4}-\d{2}[a-z]?\.zim", file.get("name") or os.path.basename(file.get("url", ""))):
        say("its zim's name doesn't match its file's")
    if page:
        if "zim" not in items.get(page.get("of"), {}):
            say("it's a page of '%s', which isn't an item with a zim" % page.get("of"))
        if not page.get("path"):
            say("its page needs a path")
    if kolibri:
        for key in ("channel", "content"):
            if not re.fullmatch(r"[0-9a-f]{32}", str(kolibri.get(key))):
                say("its kolibri needs a %s ID: 32 letters and digits" % key)


def check_list(one, items, say):
    for key in ("title", "description"):
        if not isinstance(one.get(key), str) or not one[key].strip():
            say("needs a %s" % key)
    for key in one.keys() - {"title", "description", "icon", "notice", "section"}:
        say("'%s' isn't a field that we know" % key)
    if not one.get("section"):
        say("needs at least one [[section]]")
    seen = set()
    for section in one.get("section", []):
        if not section.get("title") or not section.get("items"):
            say("each section needs a title and items")
        for name in section.get("items", []):
            if name not in items:
                say("'%s' isn't an item" % name)
            if name in seen:
                say("'%s' is there twice" % name)
            seen.add(name)


def build(root):
    """The index, and what's wrong with it."""
    problems = Problems()
    publisher = load(root, "publisher.toml")
    if not NAME.fullmatch(publisher.get("id", "")) or not publisher.get("name") or not web(publisher.get("website")):
        problems.append("publisher.toml: needs an id, a name, and a website")
    items = {n: load(os.path.join(root, "items"), n + ".toml") for n in names(root, "items")}
    lists = {n: load(os.path.join(root, "lists"), n + ".toml") for n in names(root, "lists")}
    for name, item in items.items():
        check_item(item, name, items, problems.about("items/%s.toml" % name))
    for name, one in lists.items():
        say = problems.about("lists/%s.toml" % name)
        check_list(one, items, say)
        icon = one.get("icon")
        if icon:
            path = os.path.join(root, "lists", icon)
            if not re.fullmatch(r"[a-z0-9-]+\.svg", icon) or not os.path.exists(path):
                say("its icon must be an SVG file beside it")
            else:
                with open(path, encoding="utf-8") as f:
                    one["icon"] = f.read().strip()
                if re.search(r"<script|<foreignObject|\son\w+\s*=|href\s*=|url\(\s*['\"]?http", one["icon"], re.I):
                    say("its icon can only have shapes: no scripts, links, or outside files")
    return {"format": FORMAT, "publisher": publisher, "collections": lists, "items": items}, problems


def text(index):
    return json.dumps(index, indent=1, ensure_ascii=False) + "\n"


def check_files(index, only):
    """Download each file, and compare it with its size and checksum."""
    bad = 0
    for name, item in index["items"].items():
        file = item.get("file")
        if not file or (only and name not in only):
            continue
        size, sha = 0, hashlib.sha256()
        try:
            ask = urllib.request.Request(file["url"], headers={"User-Agent": "Mozilla/5.0 (togetherings-org/collections)"})
            with urllib.request.urlopen(ask, timeout=60) as answer:
                start = answer.read(1 << 20)
                kind = start[:5]
                while start:
                    size += len(start)
                    sha.update(start)
                    start = answer.read(1 << 20)
        except OSError as e:
            print("%s: couldn't download it: %s" % (name, e))
            bad += 1
            continue
        right = size == file.get("size") and sha.hexdigest() == file.get("sha256")
        print("%s: %s\n  size = %d\n  sha256 = \"%s\"\n  starts with %r"
              % (name, "right" if right else "DIFFERENT", size, sha.hexdigest(), kind))
        bad += not right
    return bad


def main(args):
    index, problems = build(ROOT)
    for problem in problems:
        print(problem, file=sys.stderr)
    if "--files" in args:
        return 1 if check_files(index, [a for a in args if not a.startswith("--")]) or problems else 0
    if problems:
        return 1
    path, new = os.path.join(ROOT, "index.json"), text(index)
    if "--check" in args:
        try:
            with open(path, encoding="utf-8") as f:
                same = f.read() == new
        except FileNotFoundError:
            same = False
        if not same:
            print("index.json is out of date: run tools/build_index.py", file=sys.stderr)
            return 1
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    print("%d items in %d collections: all fine" % (len(index["items"]), len(index["collections"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
