#!/usr/bin/env bash
# Gets everything needed to build maps: Python packages, and OpenTTD 16.0 with its free graphics.
# All of it stays inside this folder. Linux on x86-64, or WSL on Windows.
set -euo pipefail
cd "$(dirname "$0")"
OPENTTD=openttd-16.0-linux-generic-amd64.tar.xz
OPENTTD_SHA=a9d5e76a4fd202b1674640cba185dc42cb4032865e8c21da5d1ec931bc629edb
OPENGFX=opengfx-8.0-all.zip
OPENGFX_SHA=43a0c1dabf39cb865394f3a6cc36d4da5c10ecfaaf55652043104806810903be

[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ] || { echo "Building needs Linux on x86-64, or WSL on Windows. The finished maps run everywhere."; exit 1; }
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

get() {  # address, file, checksum
	mkdir -p vendor/dl
	[ -f "vendor/dl/$2" ] || { curl -fL --retry 3 -A openttd-realmap/0.1 -o "vendor/dl/$2.part" "$1/$2" && mv "vendor/dl/$2.part" "vendor/dl/$2"; }
	echo "$3  vendor/dl/$2" | sha256sum -c --quiet || { echo "vendor/dl/$2 is not the file it should be; delete it and try again"; exit 1; }
}
if [ ! -x vendor/openttd/openttd ]; then
	get https://cdn.openttd.org/openttd-releases/16.0 "$OPENTTD" "$OPENTTD_SHA"
	mkdir -p vendor/openttd
	tar -xJf "vendor/dl/$OPENTTD" -C vendor/openttd --strip-components=1
fi
if ! ls vendor/openttd/baseset/*[Oo]pen[Gg][Ff][Xx]*.tar >/dev/null 2>&1; then
	get https://cdn.openttd.org/opengfx-releases/8.0 "$OPENGFX" "$OPENGFX_SHA"
	.venv/bin/python -I -m zipfile -e "vendor/dl/$OPENGFX" vendor/openttd/baseset/
fi
echo "Ready. Next: .venv/bin/python -m realmap new my-region --name \"My Region\" --centre LON LAT"
