#!/usr/bin/env bash
# Puts Collections on an Internet-in-a-Box (IIAB): the "collections" command, and the web server's section for
# /collections. Safe to run again. It adds no collections: "sudo collections add NAME" does. See README.md.
#
#   sudo ./install.sh            install or update it
#   sudo ./install.sh --remove   take it away. The items that it added to Kiwix and Calibre-Web stay
#
# Test mode: COLLECTIONS_ROOT=/some/folder ./install.sh writes everything under that folder, and reloads nothing.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="${COLLECTIONS_ROOT:-}"
root="${root%/}"
program=/usr/local/lib/collections
command=/usr/local/bin/collections
nginx=/etc/nginx/conf.d/collections.conf
remove=no
changed=0

case ${1:-} in
    "") ;;
    --remove) remove=yes ;;
    *) sed -n '2,9s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
if [[ -z $root && $EUID -ne 0 ]]; then
    echo "Please run: sudo $0 $*" >&2
    exit 1
fi
if [[ ! -f $root/etc/iiab/install-flags/iiab-complete ]]; then
    echo "IIAB isn't installed here, or its installer hasn't finished. Install IIAB first." >&2
    exit 1
fi

say() {
    echo "  $1"
    changed=1
}

# put FROM TO MODE: copy a file, only if it's missing or different.
put() {
    if cmp -s "$1" "$root$2" && [[ $(stat -c %a "$root$2") == "$3" ]]; then return; fi
    install -D -m "$3" "$1" "$root$2"
    say "wrote $2"
}

# take PATH: remove a file or folder of ours, if it's there.
take() {
    if [[ -e $root$1 ]]; then
        rm -rf "${root:?}$1"
        say "removed $1"
    fi
}

# The web server only gets a file that it accepts: if it refuses the new one, the old one comes back.
nginx_apply() {
    if [[ -n $root ]]; then return; fi
    if ! nginx -t -q; then
        if [[ -f $kept/nginx ]]; then cp "$kept/nginx" "$nginx"; else rm -f "$nginx"; fi
        echo "The web server doesn't accept our settings, so its files are back as they were." >&2
        exit 1
    fi
    if systemctl is-active -q nginx; then systemctl reload nginx; fi
}

if [[ $remove == no ]]; then
    echo "Collections $(cat "$here/VERSION")${root:+ (test mode, in $root)}"
else
    echo "Taking Collections away:"
fi

kept="$(mktemp -d)"
trap 'rm -rf "$kept"' EXIT
if [[ -f $root$nginx ]]; then cp "$root$nginx" "$kept/nginx"; fi

if [[ $remove == yes ]]; then
    take "$nginx"
    nginx_apply
    take "$command"
    take "$program"
    take /library/www/collections
    take /var/lib/collections
    take /etc/collections
    if [[ $changed -eq 0 ]]; then echo "  it isn't here"; fi
    exit 0
fi

for file in main.py calibre_web.py page.py page/page.css page/page.js; do
    put "$here/box/$file" "$program/$file" 644
done
put "$here/VERSION" "$program/VERSION" 644
put "$here/box/collections.sh" "$command" 755
# The admin can add other publishers here, so it's only written once.
if [[ ! -e $root/etc/collections/sources.list ]]; then
    put "$here/box/sources.list" /etc/collections/sources.list 644
fi
put "$here/box/nginx.conf" "$nginx" 644
if ! cmp -s "$kept/nginx" "$root$nginx"; then nginx_apply; fi

COLLECTIONS_ROOT="$root" python3 "$root$program/main.py" page
if [[ $changed -eq 0 ]]; then echo "  up to date"; fi
if [[ ! -s $root/var/lib/collections/state.json ]] || grep -q '"collections": \[\]' "$root/var/lib/collections/state.json"; then
    echo "To see which collections there are: sudo collections list"
fi
