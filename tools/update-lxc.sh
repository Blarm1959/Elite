#!/usr/bin/env bash
set -euo pipefail
SOURCE=/opt/elite
APP=/opt/elite-app
BASE=/var/www/elite
SITE=/etc/nginx/sites-available/elite-managed
LINK=/etc/nginx/sites-enabled/elite-managed
[[ $(id -u) == 0 ]] || { echo 'Run as root'; exit 1; }
for repo in "$SOURCE" "$APP"; do
  [[ -d "$repo/.git" ]] || { echo "Missing repository: $repo"; exit 1; }
  [[ -z $(git -C "$repo" status --porcelain) ]] || { echo "Dirty checkout: $repo"; exit 1; }
done
git -C "$APP" pull --ff-only
version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$SOURCE/build-info.json")
appversion=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$APP/build-info.json")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$version" == "$appversion" ]] || { echo "Version mismatch: $version / $appversion"; exit 1; }
files=(index.html app.js data.js config.js styles.css manifest.webmanifest logo.png icon-192.png icon-512.png build-info.json)
mkdir -p "$BASE/releases"
stage=$(mktemp -d "$BASE/releases/v${version}.XXXXXX")
old=$(readlink "$BASE/current" || true)
rollback=0
cleanup(){
  rc=$?
  if [[ $rc != 0 && $rollback == 1 ]]; then
    if [[ -n "$old" ]]; then ln -sfn "$old" "$BASE/current"; else rm -f "$BASE/current"; fi
    if [[ $newsite == 1 ]]; then rm -f "$LINK" "$SITE"; fi
    nginx -t && systemctl reload nginx || true
  fi
  if [[ $rc != 0 ]]; then rm -rf "$stage"; fi
}
newsite=0
trap cleanup EXIT
for f in "${files[@]}"; do
  git -C "$APP" show "HEAD:$f" > "$stage/$f"
done
for f in app.js data.js config.js; do node --check "$stage/$f"; done
node -e 'const fs=require("fs"),vm=require("vm"); const c={window:{}}; vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8"),c,{timeout:1000}); if(JSON.stringify(c.window.ELITE_CONFIG)!=="{}")process.exit(1)' "$stage/config.js"
if grep -Eq '<(script|link)[^>]+(src|href)=["\x27]https?://' "$stage/index.html"; then echo 'External HTML dependency detected'; exit 1; fi
grep -Fq 'function netlifyNotify(fields) { return;' "$stage/app.js"
if grep -Fq "navigator.serviceWorker.register(" "$stage/app.js"; then echo 'Service worker enabled'; exit 1; fi
chmod 755 "$stage"; chmod 644 "$stage"/*
rollback=1
if [[ ! -e "$SITE" && ! -e "$LINK" ]]; then
  newsite=1
  install -m 644 "$SOURCE/tools/elite-managed.nginx" "$SITE"
  ln -s "$SITE" "$LINK"
else
  [[ -L "$LINK" && $(readlink "$LINK") == "$SITE" ]] || { echo 'Unexpected Nginx site configuration'; exit 1; }
  cmp -s "$SOURCE/tools/elite-managed.nginx" "$SITE" || { echo 'Nginx configuration changed: review manually'; exit 1; }
fi
ln -sfn "$stage" "$BASE/current"
nginx -t
systemctl reload nginx
curl -fsS --max-time 10 http://127.0.0.1:8142/ >/dev/null
served=$(curl -fsS --max-time 10 http://127.0.0.1:8142/build-info.json | python3 -c 'import json,sys; print(json.load(sys.stdin)["version"])')
[[ "$served" == "$version" ]]
rollback=0
printf '[OK] Elite v%s deployed: http://10.83.59.142:8142/\n' "$version"
printf '[OK] Existing port 80 installation unchanged\n'
