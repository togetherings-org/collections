#!/usr/bin/env python3
"""Stands in for Calibre-Web's Python running box/calibre_web.py: puts each item in the test's own small library."""
import json
import os
import sqlite3
import sys

with open(sys.argv[2], encoding="utf-8") as job_file:
    job = json.load(job_file)
db = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(job["settings"])), "metadata.db"))
done = {}
for item in job["items"]:
    with open(item["path"], encoding="utf-8") as f:
        content = f.read()
    os.remove(item["path"])
    there = db.execute("UPDATE books SET content = ? WHERE uuid = ?", (content, item["uuid"])).rowcount
    if not there:
        db.execute("INSERT INTO books (title, uuid, content) VALUES (?, ?, ?)", (item["title"], item["uuid"], content))
    done[item["id"]] = "replaced" if there else "added"
db.commit()
print("COLLECTIONS " + json.dumps(done))
