"""Collections on a stand-in box, in a temporary folder: installing, adding, updating, and removing, with a stand-in for
Calibre-Web's own code (tests/fake_calibre_web.py) and small made-up files. Each run twice, since a second one must
change nothing. tests/run.sh runs this."""
import functools
import hashlib
import http.server
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "box"))
import main as program  # noqa: E402


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Box(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.box, self.web = self.root + "/box", self.root + "/web"
        for folder in ("etc/iiab/install-flags", "library/zims/content", "library/calibre-web/config",
                       "usr/local/calibre-web-py3", "etc/nginx/conf.d", "library/kolibri"):
            os.makedirs(os.path.join(self.box, folder))
        os.mkdir(self.web)
        open(self.box + "/etc/iiab/install-flags/iiab-complete", "w").close()
        open(self.box + "/library/calibre-web/config/app.db", "w").close()
        db = sqlite3.connect(self.box + "/library/calibre-web/metadata.db")
        db.execute("CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, uuid TEXT, content TEXT)")
        db.commit()
        db.close()
        handler = functools.partial(Quiet, directory=self.web)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = "http://127.0.0.1:%d/" % server.server_port
        self.env = dict(os.environ, COLLECTIONS_ROOT=self.box, COLLECTIONS_PYTHON=os.path.join(ROOT, "tests", "fake_calibre_web.py"),
                        COLLECTIONS_KIWIX="http://127.0.0.1:9/kiwix", no_proxy="127.0.0.1")
        self.index = {
            "format": 1, "publisher": {"id": "tester", "name": "Tester", "website": "https://example.org"},
            "collections": {"things": {"title": "Things & <more>", "description": "Some things.", "section": [
                {"title": "Sites", "items": ["page", "site"]}, {"title": "Books", "items": ["book"]},
                {"title": "Lessons", "items": ["lesson"]}]}},
            "items": {"site": self.item("Site", "website", "site_en_all_2026-01.zim", b"one", zim={"name": "site_en_all"}),
                      "book": self.item("Book <b>", "book", "book.pdf", b"first book"),
                      "page": self.item("Page", "article", page={"of": "site", "path": "Some_page"}),
                      "lesson": self.item("Lesson", "lesson", kolibri={"channel": "a" * 32, "content": "b" * 32})}}
        self.publish()
        self.install()
        with open(self.box + "/etc/collections/sources.list", "w") as f:
            f.write("# test\n%sindex.json\n" % self.address)

    def item(self, title, kind, name=None, content=b"", **where):
        item = dict(title=title, description="About it.", kind=kind, language="en", creator="Someone", license="CC BY 4.0",
                    commercial=True, copy=True, source="https://example.org/", **where)
        if name:
            with open(os.path.join(self.web, name), "wb") as f:
                f.write(content)
            item["file"] = {"url": self.address + name, "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        return item

    def publish(self):
        with open(self.web + "/index.json", "w") as f:
            json.dump(self.index, f)

    def install(self, *args):
        return subprocess.run([ROOT + "/install.sh", *args], env=self.env, capture_output=True, text=True, check=True).stdout

    def run_it(self, *args, code=0):
        run = subprocess.run([sys.executable, self.box + "/usr/local/lib/collections/main.py", *args], env=self.env,
                             capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def page(self, name="things"):
        with open("%s/library/www/collections/%s.html" % (self.box, name), encoding="utf-8") as f:
            return f.read()

    def everything(self):
        out = {}
        for folder, _, files in os.walk(self.box):
            for name in files:
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    out[path] = (f.read(), os.stat(path).st_mtime_ns)
        return out

    def books(self):
        db = sqlite3.connect(self.box + "/library/calibre-web/metadata.db")
        try:
            return db.execute("SELECT uuid, content FROM books").fetchall()
        finally:
            db.close()

    def test_add_twice(self):
        said = self.run_it("add", "things", "--yes")
        self.assertIn("Lesson isn't in this box's Kolibri", said)
        page = self.page()
        self.assertIn("/kiwix/viewer#site_en_all_2026-01/Some_page", page)
        self.assertIn('href="/kiwix/viewer#site_en_all_2026-01"', page)
        self.assertIn('href="/books/book/1"', page)
        self.assertNotIn("Lessons", page)              # nothing of that section is here
        self.assertIn("Things &amp; &lt;more&gt;", page)
        self.assertNotIn("<b>", page)
        self.assertIn("3 items", self.page("index"))
        self.assertIn("3 of its 4 items are here", self.run_it("list"))
        before = self.everything()
        self.assertIn("up to date", self.run_it("add", "things", "--yes"))
        self.assertIn("up to date", self.install())
        self.assertEqual(before, self.everything())

    def test_newer_files(self):
        self.run_it("add", "things", "--yes")
        self.index["items"]["site"] = self.item("Site", "website", "site_en_all_2026-02.zim", b"two", zim={"name": "site_en_all"})
        self.index["items"]["book"] = self.item("Book", "book", "book-2.pdf", b"second book")
        self.publish()
        self.assertIn("the older one", self.run_it("update", "--yes"))
        self.assertIn("site_en_all_2026-02/Some_page", self.page())
        self.assertEqual([c for _, c in self.books()], ["second book"])      # the same entry, with the new file
        self.assertEqual(self.books()[0][0], program.item_uuid({"id": "tester/book"}))
        self.assertEqual(len(os.listdir(self.box + "/library/zims/content")), 2)
        before = self.everything()
        self.run_it("update", "--yes")
        self.assertEqual(before, self.everything())

    def test_wrong_file(self):
        with open(self.web + "/book.pdf", "wb") as f:
            f.write(b"other book")
        self.assertIn("isn't the file that the list describes", self.run_it("add", "things", "--yes", code=1))
        self.assertEqual(self.books(), [])
        self.assertNotIn("Book", self.page())

    def test_no_internet(self):
        """From a USB drive, with no source answering."""
        usb = self.box + "/media/usb0/collections"
        shutil.copytree(self.web, usb)
        for name in os.listdir(self.web):
            os.remove(os.path.join(self.web, name))
        self.run_it("add", "things", "--yes")
        self.assertIn("/books/book/1", self.page())
        shutil.rmtree(usb)
        self.assertIn("up to date", self.run_it("update", "--yes"))

    def test_kolibri(self):
        """A lesson is found in any channel, but its own channel's copy comes first. One that isn't imported doesn't count."""
        db = sqlite3.connect(self.box + "/library/kolibri/db.sqlite3")
        db.execute("CREATE TABLE content_contentnode (id TEXT, content_id TEXT, channel_id TEXT, kind TEXT, available INTEGER)")
        rows = [("1" * 32, "b" * 32, "c" * 32, "video", 1), ("2" * 32, "b" * 32, "a" * 32, "video", 0)]
        db.executemany("INSERT INTO content_contentnode VALUES (?, ?, ?, ?, ?)", rows)
        db.commit()
        self.assertNotIn("Kolibri", self.run_it("add", "things", "--yes"))
        self.assertIn("/kolibri/learn/#/topics/c/" + "1" * 32, self.page())
        db.execute("UPDATE content_contentnode SET available = 1")
        db.commit()
        db.close()
        self.run_it("page")
        self.assertIn("/kolibri/learn/#/topics/c/" + "2" * 32, self.page())

    def test_library_address(self):
        with open(self.box + "/etc/nginx/conf.d/calibre-web-nginx.conf", "w") as f:
            f.write('location /library/ {\n    proxy_set_header X-Script-Name "/library";\n}\n')
        self.run_it("add", "things", "--yes")
        self.assertIn('href="/library/book/1"', self.page())

    def test_remove(self):
        self.run_it("add", "things", "--yes")
        self.run_it("remove", "things")
        self.assertFalse(os.path.exists(self.box + "/library/www/collections/things.html"))
        self.assertEqual(len(self.books()), 1)
        self.install("--remove")
        self.assertEqual(len(self.books()), 1)
        self.assertEqual(os.listdir(self.box + "/library/zims/content"), ["site_en_all_2026-01.zim"])
        left = [p for p in self.everything() if "collections" in p[len(self.box):]]
        self.assertEqual(left, [])
        self.assertIn("it isn't here", self.install("--remove"))

    def test_unknown(self):
        self.assertIn("No collection named nothing. There is: things", self.run_it("add", "nothing", code=1))

    def test_two_publishers(self):
        """The same name from two publishers: both can be used."""
        other = json.loads(json.dumps(self.index))
        other["publisher"]["id"] = "zebra"
        with open(self.web + "/other.json", "w") as f:
            json.dump(other, f)
        with open(self.box + "/etc/collections/sources.list", "a") as f:
            f.write(self.address + "other.json\n")
        self.assertIn("zebra-things", self.run_it("list"))


if __name__ == "__main__":
    unittest.main()
