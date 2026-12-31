#!/usr/bin/env python3
"""The pages of our own collections in a real browser, served by nginx with box/nginx.conf. With SHOTS=folder, it also
keeps pictures of them there."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "box"), os.path.join(ROOT, "tools")]
import build_index  # noqa: E402
import page as pages  # noqa: E402

folder = tempfile.mkdtemp()
www = folder + "/www"
shutil.copytree(ROOT + "/box/page", www + "/assets")
index, _ = build_index.build(ROOT)
shown = []
for name, one in index["collections"].items():
    one = dict(one, name=name, publisher=index["publisher"])
    sections = [(s, [(index["items"][i], "/there/" + i) for i in s["items"]]) for s in one["section"]]
    shown.append((one, sum(len(items) for _, items in sections)))
    with open("%s/%s.html" % (www, name), "w", encoding="utf-8") as f:
        f.write(pages.collection(one, sections))
health = dict((one["name"], count) for one, count in shown)["health"]
with open(www + "/index.html", "w", encoding="utf-8") as f:
    f.write(pages.all_collections(shown))
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
with open(ROOT + "/box/nginx.conf", encoding="utf-8") as f:
    ours = f.read().replace("/library/www/collections/", www + "/")
with open(folder + "/nginx.conf", "w", encoding="utf-8") as f:
    f.write("""events {} pid %(d)s/pid; error_log %(d)s/error.log;
http { include /etc/nginx/mime.types; access_log off; absolute_redirect off;
  client_body_temp_path %(d)s/1; proxy_temp_path %(d)s/2; fastcgi_temp_path %(d)s/3; uwsgi_temp_path %(d)s/4; scgi_temp_path %(d)s/5;
  server { listen 127.0.0.1:%(p)d;
%(ours)s
  } }""" % {"d": folder, "p": port, "ours": ours})
os.chmod(folder, 0o755)
nginx = ["nginx", "-e", folder + "/error.log", "-c", folder + "/nginx.conf"]
subprocess.run(nginx, check=True)
web, shots = "http://127.0.0.1:%d" % port, os.environ.get("SHOTS")

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-proxy-server"])
        for theme, width in (("light", 1100), ("dark", 1100), ("light", 360), ("dark", 360)):
            context = browser.new_context(color_scheme=theme, viewport={"width": width, "height": 760})
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: r.status >= 400 and "favicon" not in r.url and errors.append(r.url))
            for path, title in (("/collections", "Collections"), ("/collections/health", "Health"),
                                ("/collections/sierra-leone/", "Sierra Leone")):
                page.goto(web + path)
                assert page.title() == title, page.title()
                assert page.locator("html").get_attribute("data-theme") == theme
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "%s is too wide" % path
                if shots:
                    page.screenshot(path="%s/%s-%s-%d.png" % (shots, title.replace(" ", "-"), theme, width), full_page=True)
            assert not page.url.endswith("/"), page.url
            assert not errors, errors
            context.close()
        print("- each page, in both themes, on a computer and a phone")

        page = browser.new_page()
        page.goto(web + "/collections/health")
        box = page.get_by_label("Find in this collection")
        box.fill("MÁLARIA")
        assert page.locator("section li:visible").count() == 1
        assert page.locator("section:visible").count() == 1
        assert page.locator("#found").inner_text() == "1 item"
        box.fill("zzz")
        assert "Nothing" in page.locator("#found").inner_text()
        box.fill("")
        assert page.locator("section li:visible").count() == health
        assert page.get_by_text("can't tell you what's wrong").is_visible()
        print("- finding things in a collection")

        page.evaluate("localStorage.setItem('front-desk-theme', 'dark')")
        page.reload()
        assert page.locator("html").get_attribute("data-theme") == "dark"
        page.evaluate("setPageTheme('light')")
        assert page.locator("html").get_attribute("data-theme") == "light"
        print("- the theme chosen in Front Desk's menu")

        page = browser.new_context(java_script_enabled=False).new_page()
        page.goto(web + "/collections/health")
        assert page.locator("section li:visible").count() == health and not page.locator("#find").is_visible()
        assert page.goto(web + "/collections/no-such").status == 404
        print("- without scripts, and a collection that isn't there")
        browser.close()
finally:
    subprocess.run(nginx + ["-s", "stop"], check=False)
print("All fine")
