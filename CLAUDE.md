# Notes for working on this repository

- Collections: lists of resources on one subject (`items/`, `lists/`), and the program that adds them to an Internet-in-a-Box
  (IIAB) and makes their pages (`box/`). `docs/format.md` has the format, and `docs/box.md` has how the program works and why.
- **Never add an item without a license or written permission that allows sharing it offline,** and check it at the
  source. Never guess a field (an ISBN, a date): leave it out. An item's words say what a reader needs to know first.
- **Never rename a published item, or change how UUIDs are made** (`NAMESPACE` in `box/main.py`): every box would get its
  books twice. A test checks one.
- After changing `items/` or `lists/`, run `tools/build_index.py`, and commit `index.json` too. Boxes read it from `main`,
  so merging a change publishes it.
- No items' files in the repository. No passwords.
- **It has to work on any IIAB,** without Faya Spot or Front Desk. Never edit IIAB's own files.
- Safe to run again: a second run changes nothing. The program never deletes an item from a box.
- A list is someone else's text: escape it on pages, check names before using them as paths, and never run anything from one.
- The box's program uses Python's standard library only, and Debian 13's Python. It can't be named `collections.py`: that
  would hide Python's own module. `box/calibre_web.py` is the only part that runs in Calibre-Web's Python.
- Run `tests/run.sh` (needs curl, nginx, and Playwright's Chromium), ShellCheck, and yamllint. The tests have a stand-in for
  Calibre-Web, so after changing `box/calibre_web.py`, try it with a real one too: IIAB's and togetherings-org/calibre-web.
- Then test on the test Pi. Ask the owner before anything there that deletes data or can't be undone.
- Words people see: plain words, sentence case, active voice, and the Oxford comma. Never add a language to the pages without
  asking the owner.
- Every change adds to the CHANGELOG. The version (`VERSION`) changes only in the first pull request after a release is
  published. Changes to only items and lists don't need a release.
- Planning is in togetherings-org/plans (its README has the labels). Changes reach `main` through pull requests only, and
  the owner merges them.
