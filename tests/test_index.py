"""The checks in tools/build_index.py: a good set passes, and each kind of mistake is found."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_index  # noqa: E402

BOOK = """title = "A book"
description = "What it's about."
kind = "book"
language = "en"
creator = "Someone"
license = "CC BY 4.0"
commercial = true
copy = true
source = "https://example.org/a-book"
[file]
url = "https://example.org/a-book.pdf"
size = 12
sha256 = "%s"
""" % ("a" * 64)
SITE = BOOK.replace('"book"', '"website"').replace("a-book.pdf", "site_en_all_2026-01.zim") + '[zim]\nname = "site_en_all"\n'
PAGE = BOOK.split("[file]")[0] + '[page]\nof = "site"\npath = "Page"\n'
LIST = 'title = "Things"\ndescription = "Some things."\n[[section]]\ntitle = "All"\nitems = ["a-book", "site", "a-page"]\n'


class Index(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copy(os.path.join(ROOT, "publisher.toml"), self.root)
        for folder in ("items", "lists"):
            os.mkdir(os.path.join(self.root, folder))
        for name, text in (("a-book", BOOK), ("site", SITE), ("a-page", PAGE)):
            self.put("items/%s.toml" % name, text)
        self.put("lists/things.toml", LIST)

    def put(self, path, text):
        with open(os.path.join(self.root, path), "w", encoding="utf-8") as f:
            f.write(text)

    def problems(self):
        return "\n".join(build_index.build(self.root)[1])

    def test_good(self):
        self.assertEqual(self.problems(), "")

    def test_mistakes(self):
        for change, says in (
                (("license = \"CC BY 4.0\"\n", ""), "needs a license"),
                (("source = \"https://example.org/a-book\"\n", ""), "needs a source"),
                (("copy = true\n", ""), "needs 'copy'"),
                (("size = 12", "size = 0"), "needs a size"),
                (("a" * 64, "abc"), "needs a sha256"),
                (('"book"', '"thing"'), "its kind must be"),
                (("https://example.org/a-book.pdf", "javascript:alert(1)"), "its file needs a url"),
                (("kind =", "date = 2004-01-01\nkind ="), "its date must be"),
                (("a-book.pdf", "a-book/"), "its file needs a name"),
                (("title = ", "titel = "), "'titel' isn't a field")):
            with self.subTest(says):
                self.put("items/a-book.toml", BOOK.replace(*change))
                self.assertIn(says, self.problems())

    def test_page_of_nothing(self):
        self.put("items/a-page.toml", PAGE.replace('of = "site"', 'of = "a-book"'))
        self.assertIn("isn't an item with a zim", self.problems())

    def test_zim_name(self):
        self.put("items/site.toml", SITE.replace('name = "site_en_all"', 'name = "site_en"'))
        self.assertIn("doesn't match", self.problems())

    def test_lists(self):
        self.put("lists/things.toml", LIST.replace('"a-book", ', '"no-such", "site", '))
        self.assertIn("'no-such' isn't an item", self.problems())
        self.assertIn("'site' is there twice", self.problems())

    def test_icon_with_script(self):
        self.put("lists/things.svg", "<svg><script>1</script></svg>")
        self.put("lists/things.toml", 'icon = "things.svg"\n' + LIST)
        self.assertIn("only have shapes", self.problems())

    def test_ids_stay(self):
        """An item's UUID is made from its name. If this ever changes, every box gets every book twice."""
        sys.path.insert(0, os.path.join(ROOT, "box"))
        import main as box
        self.assertEqual(box.item_uuid({"id": "togetherings/trc-report-children"}), "1e49ceed-3844-58d9-b680-c7942a56b01c")


if __name__ == "__main__":
    unittest.main()
