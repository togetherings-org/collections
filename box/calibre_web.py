"""Adds items to Calibre-Web with its own code. main.py runs this with Calibre-Web's Python, from its folder, and gives
it a file that says what to add. It prints one line, "COLLECTIONS {id: "added", "replaced", or what went wrong}"."""
import json
import os
import shutil
import sys

job = json.load(open(sys.argv[1], encoding="utf-8"))
sys.argv = ["cps.py", "-p", job["settings"]]
sys.path[0] = os.getcwd()

from cps import calibre_db, config, constants, create_app, ub  # noqa: E402

app = create_app()

from flask import g  # noqa: E402
from cps import editbooks, isoLanguages  # noqa: E402
from cps.db import Books  # noqa: E402

BOOK_META = ("title", "author", "description", "tags", "languages", "publisher", "pubdate", "identifiers")


def replace(book, path):
    """Put a new version of the file in the same entry, so shelves and reading places stay."""
    kind = os.path.splitext(path)[1][1:].upper()
    data = next((d for d in book.data if d.format.upper() == kind), None)
    if data is None:
        return "the library has it, but not as %s" % kind
    old = os.path.join(config.get_book_path(), book.path, data.name + "." + data.format.lower())
    shutil.copyfile(path, old + ".new")
    shutil.copystat(old, old + ".new")
    os.replace(old + ".new", old)
    os.utime(old)
    data.uncompressed_size = os.path.getsize(old)
    calibre_db.session.commit()
    os.remove(path)
    return "replaced"


def add(item):
    book = calibre_db.session.query(Books).filter(Books.uuid == item["uuid"]).first()
    if book is not None:
        return replace(book, item["path"])
    item["languages"] = isoLanguages.get_lang3(item["languages"].split("-")[0])     # "en" is "eng" there
    number = editbooks.move_mediafile(item["path"], **{k: item[k] for k in BOOK_META})[0]
    book = calibre_db.session.query(Books).filter(Books.id == number).first()
    book.uuid = item["uuid"]        # Calibre-Web gives each book a random one
    calibre_db.session.commit()
    return "added"


done = {}
with app.test_request_context():
    g._login_user = ub.session.query(ub.User).filter(
        ub.User.role.op("&")(constants.ROLE_ADMIN) == constants.ROLE_ADMIN).first()
    g.media_task = True
    for one in job["items"]:
        try:
            done[one["id"]] = add(one)
        except Exception as e:  # noqa: BLE001  one bad file shouldn't stop the others
            calibre_db.session.rollback()
            done[one["id"]] = "%s: %s" % (type(e).__name__, e)
print("COLLECTIONS " + json.dumps(done), flush=True)
os._exit(0)     # its background threads would keep it running
