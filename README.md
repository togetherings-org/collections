# Collections

Collections bring together what an [Internet-in-a-Box](https://internet-in-a-box.org) (IIAB) has on one subject, wherever it
is on the box: articles in Kiwix, books and videos in Calibre-Web, and lessons in Kolibri. Each collection has a page with
links to all of them, and this repository's importer adds what's missing.

| Collection | On a box |
|---|---|
| Sierra Leone: the country's history, stories, and places | `/collections/sierra-leone` |
| Health: illnesses, medicines, and staying well | `/collections/health` |

Both are small for now, to try each kind of item. [What's planned](https://github.com/togetherings-org/plans/issues/92)
has the rest.

## Put them on a box

You need a box with IIAB. In a copy of this repository on the box:

```
sudo ./install.sh
sudo collections list
sudo collections add sierra-leone health
```

`add` says what it will download and how large it is, and asks before it starts. If the internet stops halfway, run it
again: it carries on from there. When it's done, open `/collections` on the box.

| Command | What it does |
|---|---|
| `sudo collections list` | Shows the collections there are, and how much of each is on this box |
| `sudo collections add NAME` | Adds a collection's items to the box, and makes its page |
| `sudo collections update` | Gets newer lists and files for the collections on this box |
| `sudo collections page` | Makes the pages again, after you add or remove something in Kiwix, Calibre-Web, or Kolibri |
| `sudo collections remove NAME` | Takes a collection's page away. Its items stay |

A page only shows what's on the box, so a box without Kolibri, or without a large website, still has pages where every link
works.

**Without internet:** put a folder named `collections` on a USB drive, with `index.json` from this repository and the
items' files. `add` and `update` look there first. For a folder somewhere else, add `--from FOLDER`.

**To take it all away:** `sudo ./install.sh --remove`. What it added to Kiwix and Calibre-Web stays.

## Words

- **Item:** one article, website, book, video, lesson, or game.
- **Collection:** a chosen set of items, and its page.
- **Index:** `index.json`, the one file that a box reads. It has every item and collection from one publisher.
- **Publisher:** whoever chooses the items, like Togetherings here. A box can have collections from several.

## More

- [docs/format.md](docs/format.md): how to add an item or a collection
- [docs/box.md](docs/box.md): how it works on a box, and why it's made this way

The code has the [MIT license](LICENSE). Each item has its own license, which its file and the page both name.
