# Items and collections

Each item is a file in `items/`, and each collection is a file in `lists/`. After changing one, run
`python3 tools/build_index.py`, which checks them all and writes `index.json`. It needs Python 3.11 or newer, and nothing
else.

## Before you add an item

- **Its license, or its owner's written permission, must allow sharing it on a box without internet.** "Free to read online"
  isn't enough. If you aren't sure, open an issue instead.
- Its file never goes in this repository, only its address.

## An item

The file's name is the item's name for good: `items/trc-report-children.toml` is `togetherings/trc-report-children`. Boxes
use it to know which items they have already, so **never change the name of an item after it's published**, and never use an
old name for something else.

```toml
title = "Truth and Reconciliation Commission report for the children of Sierra Leone"
description = "The civil war as children lived through it, and what the Commission asked for afterwards."
kind = "book"
language = "en"
creator = "Sierra Leone Truth and Reconciliation Commission"
date = "2004"
license = "CC BY-NC-ND 3.0"
license_url = "https://creativecommons.org/licenses/by-nc-nd/3.0/"
commercial = false
copy = true
source = "https://www.sierraleonetrc.org/"
tags = ["Sierra Leone", "History", "Civil war"]

[file]
url = "https://www.sierraleonetrc.org/downloads/childrensreport.pdf"
size = 1234567
sha256 = "..."
```

| Field | What it is | Needed |
|---|---|---|
| `title` | Its own title | Yes |
| `description` | What it is, in a sentence or two. Say who it's for if it isn't for everyone, and if it has violence or old views | Yes |
| `kind` | `article`, `audio`, `book`, `game`, `lesson`, `video`, or `website` | Yes |
| `language` | Its language's code, like `en`, or `kri` for Krio | Yes |
| `creator` | Who made it. For more than one: `["First Person", "Second Person"]` | Yes |
| `publisher` | Who published it, if that's someone else | |
| `date` | When it was made: `"2004"`, `"2004-10"`, or `"2004-10-05"` | |
| `license`, `license_url` | Its license's short name and address. For permission, say what was allowed | The name |
| `commercial` | Whether the license allows using it to make money | Yes |
| `copy` | Whether a box may pass it on to other boxes | Yes |
| `source` | The web page that it comes from | Yes |
| `tags` | A few subjects, which people can search for | |
| `[identifiers]` | `isbn`, `doi`, `gutenberg`, or `internet_archive`, if it has one | |

### Where it is

Each item has one of these:

| For | Add | A box puts it in |
|---|---|---|
| A book, video, or audio | `[file]` | Calibre-Web |
| A website as a ZIM file | `[zim]` with `name`, the file's name without its date, and `[file]` | Kiwix |
| One page of a website that's an item | `[page]` with `of`, the website's item, and `path`, the page's address in it | Kiwix |
| A lesson or game in Kolibri | `[kolibri]` with `channel` and `content`, their IDs | Import it in Kolibri yourself, for now |

`[file]` has the `url`, the `size` in bytes, and the `sha256`. If the address doesn't end with the file's name, add
`name`. To get the size and SHA-256, open a pull request without them, and look in the log of the **Files** check. Or run
`python3 tools/build_index.py --files NAME`.

A lesson's content ID stays the same in every Kolibri channel that has it, so the page finds it in any of them. The channel
only says where to import it from.

**When a file changes,** change its `url`, `size`, and `sha256`. Boxes get the new one with `sudo collections update`, and
put it in the same place in the library. Never put a different file at an address that's published.

## A collection

The file's name is the page's address: `lists/health.toml` is `/collections/health`.

```toml
title = "Health"
description = "Illnesses, medicines, and staying well."
icon = "health.svg"                 # beside it: only shapes, no scripts or links
notice = "Shown at the top."        # only if people need to know something first

[[section]]
title = "For everyone"
note = "Shown under the title."     # not needed
items = ["wikipedia-malaria", "nhs-medicines"]
```

An item can be in several collections.
