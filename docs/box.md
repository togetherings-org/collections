# How it works on a box

`install.sh` puts the program in `/usr/local/lib/collections`, the `collections` command in `/usr/local/bin`, and the web
server's section in `/etc/nginx/conf.d/collections.conf`. It needs only what IIAB has.

| Place | What's there |
|---|---|
| `/etc/collections/sources.list` | The address of each publisher's index, one on a line. The admin can add others |
| `/var/lib/collections/` | A copy of each index, and which collections this box has |
| `/library/www/collections/` | The pages |

## Finding an item

The pages have ordinary links, made when `collections` runs, so they work without scripts and cost the box nothing.

- **A website:** the newest file in `/library/zims/content` with the ZIM's name and any date. When you add a newer
  file, run `sudo collections page`.
- **A page of a website:** the same, if Kiwix says that the page is there. A smaller edition may not have it.
- **A book, video, or audio:** by its UUID in Calibre-Web's library. The UUID is made from the item's name (a UUID
  version 5), so it's the same on every box, and stays when someone changes the title there. The book's page also has the
  item's name, as the identifier `collections`.
- **A lesson:** by its content ID in Kolibri's database, in any channel, if it's imported.

## Adding an item

- Each file is checked against the index's size and SHA-256 before it goes anywhere.
- **Kiwix:** the file goes in with IIAB's others, and `iiab-make-kiwix-lib` tells Kiwix. When a newer one comes, the old
  one stays too, until someone removes it in IIAB's Admin Console.
- **Calibre-Web:** its own code adds the book, so covers and folders are as if someone had uploaded it. A newer file goes
  in the same entry, so shelves and links stay. It works with IIAB's Calibre-Web, and with Togetherings' own.
- 1 GB always stays free.
- It never deletes an item.

## Choices

- **A list can only name files, never programs.** That's what makes it safe enough to use someone else's. Everything
  from a list is escaped on the pages, and a collection's picture is shown as an image, where scripts never run.
- **Two publishers can use the same name.** An item's full name starts with its publisher's id. When two collections have
  the same address, the second one's starts with the publisher's id too.
- **No accounts and no database.** Anyone on the box can open the pages. Calibre-Web and Kolibri still decide who can open
  what's in them.
- **It works without Front Desk.** With [Front Desk](https://github.com/togetherings-org/front-desk), the pages follow the
  theme that people choose in its menu.

## Testing without a box

`COLLECTIONS_ROOT=/some/folder ./install.sh` writes everything under that folder, and `collections` uses it too.
`tests/run.sh` runs every test.
