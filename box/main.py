#!/usr/bin/env python3
"""Collections on an Internet-in-a-Box: adds their items to the box, and makes their pages at /collections.

    sudo collections list                    the collections there are, and what's on this box
    sudo collections add NAME... [--from FOLDER] [--yes]
                                             add collections: gets what's missing, then makes the pages
    sudo collections update [--from FOLDER] [--yes]
                                             the same, for the collections that this box has already
    sudo collections page                    only make the pages again
    sudo collections remove NAME...          take a collection's page away. Its items stay

Where it looks: FOLDER, then a folder named "collections" on a USB drive, then the internet. It never deletes an item.
How it works is in docs/box.md. Standard library only."""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

import page

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("COLLECTIONS_ROOT", "").rstrip("/")   # test mode: a folder that stands in for /
SOURCES = ROOT + "/etc/collections/sources.list"
STATE = ROOT + "/var/lib/collections"
PAGES = ROOT + "/library/www/collections"
ZIMS = ROOT + "/library/zims/content"
LIBRARY = ROOT + "/library/calibre-web"
CALIBRE_WEB = ROOT + "/usr/local/calibre-web-py3"
KOLIBRI = ROOT + "/library/kolibri/db.sqlite3"
KIWIX = os.environ.get("COLLECTIONS_KIWIX", "http://127.0.0.1:3000/kiwix")
FORMAT = 1
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# Every publisher's items get their UUIDs from this one, so an item has the same UUID on every box. Never change it.
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "togetherings.org")


def say(text):
    print("  " + text, flush=True)


def warn(text):
    print("  " + text, file=sys.stderr, flush=True)


def read_json(path, otherwise):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return otherwise


def write(path, text):
    """Write a file only if it's different. True when it did."""
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path + ".new", 0o644)
    os.replace(path + ".new", path)
    return True


# --- The indexes -----------------------------------------------------------------------------------

def good_index(index):
    return (isinstance(index, dict) and index.get("format") == FORMAT and isinstance(index.get("items"), dict)
            and isinstance(index.get("collections"), dict) and NAME.fullmatch(index.get("publisher", {}).get("id", ""))
            and all(NAME.fullmatch(n) for n in [*index["items"], *index["collections"]]))


def folders(chosen):
    if chosen:
        if not os.path.isdir(chosen):
            sys.exit("There's no folder %s" % chosen)
        return [chosen]
    return [d for d in sorted(glob.glob(ROOT + "/media/*/collections")) if os.path.isdir(d)]


def refresh(places):
    """Get each source's newest index, from the folders and the internet, and keep a copy for when neither is there."""
    found = {}
    for folder in places:
        for path in sorted(glob.glob(os.path.join(folder, "index*.json"))):
            index = read_json(path, None)
            if good_index(index):
                found[index["publisher"]["id"]] = index
            else:
                warn("%s isn't an index that this version can read" % path)
    try:
        with open(SOURCES, encoding="utf-8") as f:
            addresses = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    except FileNotFoundError:
        addresses = []
    for address in addresses:
        try:
            with urllib.request.urlopen(address, timeout=20) as answer:
                index = json.loads(answer.read(20_000_000))
        except (OSError, ValueError) as e:
            warn("couldn't get %s (%s): using the copy from before, if there is one" % (address, e))
            continue
        if good_index(index):
            found.setdefault(index["publisher"]["id"], index)
        else:
            warn("%s isn't an index that this version can read" % address)
    for publisher, index in found.items():
        write("%s/sources/%s.json" % (STATE, publisher), json.dumps(index, indent=1, ensure_ascii=False) + "\n")


class Catalog:
    """Every source's collections and items, by name. An item's full name starts with its publisher's id."""
    def __init__(self):
        self.collections, self.items, self.publishers = {}, {}, {}
        for path in sorted(glob.glob(STATE + "/sources/*.json")):
            index = read_json(path, None)
            if not good_index(index):
                continue
            who = index["publisher"]
            self.publishers[who["id"]] = who
            for name, item in index["items"].items():
                self.items["%s/%s" % (who["id"], name)] = dict(item, id="%s/%s" % (who["id"], name))
            for name, one in index["collections"].items():
                # Two sources with the same name: the second one's address starts with its publisher.
                address = name if name not in self.collections else "%s-%s" % (who["id"], name)
                self.collections[address] = dict(one, name=address, publisher=who)

    def of(self, one, parents=True):
        """A collection's items, by full name, with the websites that its pages are in."""
        out = {}
        for section in one["section"]:
            for name in section["items"]:
                item = self.items.get("%s/%s" % (one["publisher"]["id"], name))
                if item:
                    out[item["id"]] = item
                    parent = self.parent(item)
                    if parents and parent:
                        out[parent["id"]] = parent
        return out

    def parent(self, item):
        if "page" not in item:
            return None
        return self.items.get("%s/%s" % (item["id"].split("/")[0], item["page"]["of"]))


def item_uuid(item):
    return str(uuid.uuid5(NAMESPACE, item["id"]))


# --- What's on the box -----------------------------------------------------------------------------

def zim_here(name):
    """The newest of the box's files for a ZIM, without .zim, or None."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or not os.path.isdir(ZIMS):
        return None
    dated = re.compile(re.escape(name) + r"_\d{4}-\d{2}[a-z]?\.zim")
    files = sorted(f for f in os.listdir(ZIMS) if dated.fullmatch(f))
    return files[-1][:-4] if files else None


def zim_page_here(zim, path):
    """Whether a ZIM has a page. When Kiwix isn't answering, we believe the list."""
    try:
        with urllib.request.urlopen("%s/content/%s/%s" % (KIWIX, zim, urllib.parse.quote(path)), timeout=10):
            return True
    except urllib.error.HTTPError as e:
        return e.code != 404
    except OSError:
        return True


def look(path, query, values=()):
    """Rows from one of the box's databases, without changing it."""
    if not os.path.exists(path):
        return []
    try:
        db = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(path), uri=True, timeout=30)
        try:
            return db.execute(query, values).fetchall()
        finally:
            db.close()
    except sqlite3.Error as e:
        warn("couldn't read %s: %s" % (path, e))
        return []


def book_here(item):
    rows = look(LIBRARY + "/metadata.db", "SELECT id FROM books WHERE uuid = ?", (item_uuid(item),))
    return rows[0][0] if rows else None


def library_address():
    try:
        with open(ROOT + "/etc/nginx/conf.d/calibre-web-nginx.conf", encoding="utf-8") as f:
            return re.search(r'X-Script-Name\s+"(/[\w-]+)"', f.read())[1]
    except (OSError, TypeError):
        return "/books"


def lesson_here(where):
    """A Kolibri resource by its content ID, which is the same in every channel. The list's own channel comes first."""
    rows = look(KOLIBRI, "SELECT id, kind FROM content_contentnode WHERE content_id = ? AND available "
                "ORDER BY channel_id != ? LIMIT 1", (where["content"], where["channel"]))
    return rows[0] if rows else None


def address_of(item, catalog):
    """Where an item opens on this box, or None when it isn't here."""
    if "page" in item:
        parent = catalog.parent(item)
        zim = parent and zim_here(parent["zim"]["name"])
        path = item["page"]["path"]
        return "/kiwix/viewer#%s/%s" % (zim, urllib.parse.quote(path)) if zim and zim_page_here(zim, path) else None
    if "zim" in item:
        zim = zim_here(item["zim"]["name"])
        return "/kiwix/viewer#" + zim if zim else None
    if "kolibri" in item:
        node = lesson_here(item["kolibri"])
        return "/kolibri/learn/#/topics/%s/%s" % ("t" if node[1] == "topic" else "c", node[0]) if node else None
    number = book_here(item)
    return "%s/book/%d" % (library_address(), number) if number else None


# --- Getting files ---------------------------------------------------------------------------------

def file_name(item):
    name = item["file"].get("name") or os.path.basename(urllib.parse.urlsplit(item["file"]["url"]).path)
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name.startswith("."):
        raise ValueError("a file name that isn't safe to use")
    return name


def sha256(path):
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            sha.update(block)
    return sha.hexdigest()


def get(item, places, work):
    """The item's file in the folder "work", checked, or None. A download that was cut off carries on the next time."""
    want, name = item["file"], file_name(item)
    path = os.path.join(work, name)
    for folder in places:
        copy = os.path.join(folder, name)
        if os.path.isfile(copy) and os.path.getsize(copy) == want["size"]:
            say("copying %s from %s" % (name, folder))
            shutil.copyfile(copy, path)
            break
    else:
        say("downloading %s (%s)" % (name, page.size(want["size"])))
        command = ["curl", "-fsSL", "--connect-timeout", "20", "--speed-limit", "1000", "--speed-time", "60", "--retry", "3",
                   "-A", "Mozilla/5.0 (togetherings-org/collections)", "-C", "-", "-o", path, want["url"]]
        code = subprocess.run(command).returncode
        if code == 33:                      # the server can't carry on from the middle
            os.remove(path)
            code = subprocess.run(command).returncode
        if code:
            warn("couldn't download %s: the next run carries on from here" % name)
            return None
    if os.path.getsize(path) != want["size"] or sha256(path) != want["sha256"]:
        os.remove(path)
        warn("%s isn't the file that the list describes, so it was removed" % name)
        return None
    return path


def add_zim(item, places):
    old = zim_here(item["zim"]["name"])
    os.makedirs(ZIMS, exist_ok=True)
    work = ROOT + "/library/zims/collections-downloads"     # on the same drive, so moving it in is quick
    os.makedirs(work, exist_ok=True)
    path = get(item, places, work)
    if not path:
        return False
    os.chmod(path, 0o644)
    os.replace(path, os.path.join(ZIMS, os.path.basename(path)))
    say("added " + item["title"])
    if old:
        say("the older one, %s.zim, is still here too: IIAB's Admin Console can remove it" % old)
    return True


def add_books(books, places, state):
    """Books, videos, and audio go in with Calibre-Web's own code (calibre_web.py), run by its own Python."""
    work = LIBRARY + "-collections-downloads"
    os.makedirs(work, exist_ok=True)
    job = []
    for item in books:
        path = get(item, places, work)
        if path:
            credit = "From %s. License: %s." % (item.get("publisher") or page.people(item["creator"]), item["license"])
            job.append({"id": item["id"], "uuid": item_uuid(item), "path": path, "title": item["title"],
                        "author": " & ".join(page.names(item["creator"])), "description": "%s\n%s" % (item["description"], credit),
                        "tags": ", ".join(item.get("tags", [])), "languages": item["language"],
                        "publisher": item.get("publisher", ""), "pubdate": item["date"] + "-01-01"[len(item["date"]) - 4:] if item.get("date") else "",
                        "identifiers": [["collections", item["id"]], *map(list, item.get("identifiers", {}).items())]})
    if not job:
        return False
    env = dict(os.environ)
    show = subprocess.run(["systemctl", "show", "-p", "Environment", "--value", "calibre-web"], capture_output=True, text=True)
    env.update(p.split("=", 1) for p in show.stdout.split() if "=" in p)
    if env.get("TMPDIR"):
        os.makedirs(env["TMPDIR"], exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", dir=work, encoding="utf-8") as f:
        json.dump({"settings": LIBRARY + "/config/app.db", "items": job}, f)
        f.flush()
        run = subprocess.run([os.environ.get("COLLECTIONS_PYTHON", CALIBRE_WEB + "/.venv/bin/python3"),
                              os.path.join(HERE, "calibre_web.py"), f.name],
                             cwd=CALIBRE_WEB, env=env, capture_output=True, text=True)
    done = [json.loads(line.split(" ", 1)[1]) for line in run.stdout.splitlines() if line.startswith("COLLECTIONS ")]
    if not done:
        warn("Calibre-Web couldn't add them:\n" + (run.stderr or run.stdout).strip()[-1500:])
        return False
    titles = {item["id"]: item for item in books}
    for name, what in done[0].items():
        if what in ("added", "replaced"):
            say("%s %s" % ("added" if what == "added" else "updated", titles[name]["title"]))
            state["books"][name] = titles[name]["file"]["sha256"]
        else:
            warn("couldn't add %s: %s" % (titles[name]["title"], what))
    if not ROOT:
        subprocess.run(["systemctl", "try-restart", "calibre-web"], check=True)
    return any(what in ("added", "replaced") for what in done[0].values())


def missing(items, state):
    """The ZIMs and books to get: not on the box, or an older one than the list's."""
    zims, books, lessons = [], [], []
    for item in items.values():
        if "zim" in item:
            here = zim_here(item["zim"]["name"])
            if "file" in item and (not here or here + ".zim" < file_name(item)):
                zims.append(item)
        elif "kolibri" in item:
            if not lesson_here(item["kolibri"]):
                lessons.append(item)
        elif "file" in item:
            if not book_here(item):
                books.append(item)
            elif state["books"].setdefault(item["id"], item["file"]["sha256"]) != item["file"]["sha256"]:
                books.append(item)
    return zims, books, lessons


def add(names, args, catalog, state):
    items = {}
    for name in names:
        items.update(catalog.of(catalog.collections[name]))
    zims, books, lessons = missing(items, state)
    if zims and not (os.path.isdir(ZIMS) or ROOT):
        warn("Kiwix isn't on this box: skipped " + ", ".join(i["title"] for i in zims))
        zims = []
    if books and not os.path.exists(LIBRARY + "/config/app.db"):
        warn("Calibre-Web isn't on this box: skipped " + ", ".join(i["title"] for i in books))
        books = []
    for item in lessons:
        warn("%s isn't in this box's Kolibri. Import it there, then run: sudo collections page" % item["title"])
    room = shutil.disk_usage(ROOT + "/library" if os.path.isdir(ROOT + "/library") else "/").free
    total = sum(i["file"]["size"] for i in zims + books)
    if total:
        print("To add: %d item(s), %s" % (len(zims + books), page.size(total)))
        for item in zims + books:
            say("%s (%s)" % (item["title"], page.size(item["file"]["size"])))
        if room < total + 1_000_000_000:
            sys.exit("There isn't enough room: the box has %s free, and 1 GB should be left over." % page.size(room))
        if not args.yes and sys.stdin.isatty() and input("Go ahead? [Y/n] ").strip().lower() in ("n", "no"):
            sys.exit("Nothing was added.")
    places = folders(args.folder)
    if [i for i in zims if add_zim(i, places)] and not ROOT:
        subprocess.run(["iiab-make-kiwix-lib"], stdout=subprocess.DEVNULL, check=True)
    if books:
        add_books(books, places, state)
    for work in (ROOT + "/library/zims/collections-downloads", LIBRARY + "-collections-downloads"):
        try:
            os.rmdir(work)                  # only when it's empty: a download that was cut off stays
        except OSError:
            pass
    # Say so with the exit code, for whatever ran this, if one that we tried to add is still missing.
    tried = {i["id"] for i in zims + books}
    return not any(i["id"] in tried for kind in missing(items, state)[:2] for i in kind)


def make_pages(catalog, state):
    """The page of each collection that this box has, and the list of them."""
    shown, changed = [], 0
    for name in state["collections"]:
        one = catalog.collections.get(name)
        if not one:
            warn("'%s' isn't in any source now, so it has no page" % name)
            continue
        sections = []
        for section in one["section"]:
            items = [catalog.items.get("%s/%s" % (one["publisher"]["id"], n)) for n in section["items"]]
            here = [(item, address_of(item, catalog)) for item in items if item]
            here = [(item, address) for item, address in here if address]
            if here:
                sections.append((section, here))
        if sections:
            shown.append((one, sections))
    want = {"index.html": page.all_collections([(one, sum(len(h) for _, h in s)) for one, s in shown])}
    for one, sections in shown:
        want[one["name"] + ".html"] = page.collection(one, sections)
    for name in ("page.css", "page.js"):
        with open(os.path.join(HERE, "page", name), encoding="utf-8") as f:
            want["assets/" + name] = f.read()
    for name, text in want.items():
        changed += write(os.path.join(PAGES, name), text)
    for path in glob.glob(PAGES + "/*.html"):
        if os.path.basename(path) not in want:
            os.remove(path)
            changed += 1
    count = sum(len(h) for _, s in shown for _, h in s)
    say("%s: %d item(s) in %d collection(s), at /collections"
        % ("made the pages" if changed else "the pages are up to date", count, len(shown)))


def main():
    parser = argparse.ArgumentParser(prog="collections", description="Collections on this box.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, what in (("list", "what there is"), ("add", "add collections"), ("update", "update this box's collections"),
                       ("page", "make the pages again"), ("remove", "take a collection's page away")):
        one = commands.add_parser(name, help=what)
        if name in ("add", "remove"):
            one.add_argument("names", nargs="+", metavar="NAME")
        if name in ("list", "add", "update"):
            one.add_argument("--from", dest="folder", metavar="FOLDER", help="look in this folder first")
        if name in ("add", "update"):
            one.add_argument("--yes", action="store_true", help="don't ask before downloading")
    args = parser.parse_args()
    if not ROOT and os.geteuid():
        sys.exit("Please run: sudo collections " + " ".join(sys.argv[1:]))
    if args.command in ("list", "add", "update"):
        refresh(folders(args.folder))
    catalog = Catalog()
    state = read_json(STATE + "/state.json", {"collections": [], "books": {}})
    fine = True
    if args.command == "list":
        for name, one in catalog.collections.items():
            items = catalog.of(one, parents=False)
            here = sum(1 for item in items.values() if address_of(item, catalog))
            print("%s%s: %s (%s). %d of its %d items are here."
                  % ("* " if name in state["collections"] else "  ", name, one["title"], one["publisher"]["name"], here, len(items)))
        print("* is on this box" if catalog.collections else "No collections found. Is there internet?")
        return 0
    if args.command == "add":
        unknown = [n for n in args.names if n not in catalog.collections]
        if unknown:
            sys.exit("No collection named %s. There is: %s" % (", ".join(unknown), ", ".join(catalog.collections) or "none"))
        state["collections"] += [n for n in dict.fromkeys(args.names) if n not in state["collections"]]
        fine = add(args.names, args, catalog, state)
    elif args.command == "update":
        fine = add([n for n in state["collections"] if n in catalog.collections], args, catalog, state)
    elif args.command == "remove":
        state["collections"] = [n for n in state["collections"] if n not in args.names]
    write(STATE + "/state.json", json.dumps(state, indent=1, sort_keys=True) + "\n")
    make_pages(catalog, state)
    return 0 if fine else 1


if __name__ == "__main__":
    sys.exit(main())
