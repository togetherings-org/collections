"""The pages of the collections. Everything that comes from a list is escaped, since a list can be someone else's."""
import base64
from html import escape

KINDS = {"article": "Article", "audio": "Audio", "book": "Book", "game": "Game", "lesson": "Lesson", "video": "Video",
         "website": "Website"}

SHELL = """<!DOCTYPE html>
<!-- Collections (github.com/togetherings-org/collections): made by "collections page". Changes here are lost. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title}</title>
<link rel="stylesheet" href="/collections/assets/page.css">
<script src="/collections/assets/page.js"></script>
</head>
<body>
<a class="skip" href="#main">Skip to the list</a>
<nav aria-label="Where you are">{trail}</nav>
<main id="main" tabindex="-1">
{body}
</main>
</body>
</html>
"""


def size(count):
    for unit, large in (("GB", 1e9), ("MB", 1e6)):
        if count >= large:
            return "%.1f %s" % (count / large, unit)
    return "%d KB" % max(1, round(count / 1000))


def names(creator):
    """Who made it: one name, or a list of them."""
    return [creator] if isinstance(creator, str) else creator


def people(creator):
    all_names = names(creator)
    return " and ".join(all_names) if len(all_names) < 3 else ", ".join(all_names[:-1]) + ", and " + all_names[-1]


def icon(one):
    """The picture as an image of its own: a browser never runs scripts inside one."""
    if not one.get("icon"):
        return '<span class="icon" aria-hidden="true"></span>'
    data = base64.b64encode(one["icon"].encode()).decode()
    return '<img class="icon" src="data:image/svg+xml;base64,%s" alt="">' % data


def kind(item):
    name = KINDS.get(item["kind"], "Item")
    file = item.get("file", {})
    ending = (file.get("name") or file.get("url", "")).rsplit(".", 1)[-1].upper()
    return "%s, %s" % (name, ending) if item["kind"] == "book" and ending in ("PDF", "EPUB") else name


def card(item, address):
    credit = "%s. %s" % (escape(people(item["creator"])), escape(item["license"]))
    words = " ".join([item["title"], item["description"], people(item["creator"]), kind(item), *item.get("tags", [])])
    return """<li data-words="{words}">
<a href="{address}"><span class="kind">{kind}</span><span class="title">{title}</span></a>
<p>{description}</p>
<p class="credit">{credit}</p>
</li>""".format(words=escape(words.lower()), address=escape(address), kind=escape(kind(item)), title=escape(item["title"]),
                description=escape(item["description"]), credit=credit)


def collection(one, sections):
    count = sum(len(items) for _, items in sections)
    body = ['<header class="about">%s<div><h1>%s</h1><p>%s</p></div></header>'
            % (icon(one), escape(one["title"]), escape(one["description"]))]
    if one.get("notice"):
        body.append('<p class="notice">%s</p>' % escape(one["notice"]))
    # Only with a few items or more, and only with scripts on (page.js shows it).
    if count > 4:
        body.append('<div class="find" hidden><label for="find">Find in this collection</label>'
                    '<input type="search" id="find" autocomplete="off"><p id="found" role="status"></p></div>')
    for section, items in sections:
        body.append("<section>\n<h2>%s</h2>" % escape(section["title"]))
        if section.get("note"):
            body.append('<p class="note">%s</p>' % escape(section["note"]))
        body.append("<ul>\n%s\n</ul>\n</section>" % "\n".join(card(*item) for item in items))
    body.append('<p class="by">Put together by %s.</p>' % escape(one["publisher"]["name"]))
    trail = '<a href="/home/">Home</a> <a href="/collections">Collections</a>'
    return SHELL.format(title=escape(one["title"]), trail=trail, body="\n".join(body))


def all_collections(shown):
    if shown:
        cards = "\n".join('<li><a href="/collections/%s">%s<span><span class="title">%s</span><span class="what">%s</span>'
                          '<span class="count">%d item%s</span></span></a></li>'
                          % (escape(one["name"]), icon(one), escape(one["title"]), escape(one["description"]), count,
                             "" if count == 1 else "s") for one, count in shown)
        body = '<h1>Collections</h1>\n<ul class="all">\n%s\n</ul>' % cards
    else:
        body = "<h1>Collections</h1>\n<p>There are no collections on this box yet.</p>"
    return SHELL.format(title="Collections", trail='<a href="/home/">Home</a>', body=body)
