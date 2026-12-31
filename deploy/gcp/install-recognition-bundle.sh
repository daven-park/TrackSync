#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || ! -d "$1" || ( ${2-clews-069} != clews-069 && ${2-clews-069} != clews-127 && ${2-clews-069} != clews-129 && ${2-clews-069} != clews-140 ) ]]; then
    echo "usage: $0 <staging-dir> [clews-069|clews-127|clews-129|clews-140]" >&2
    exit 2
fi
name=${2-clews-069}
: "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}"

case "$name" in
    clews-069)
        FILE_HASHES=$(cat <<'HASHES'
aad2786a430bad211f26ff9be0f72b5f1d4795f081c81a689c23507668521c67  references.npz
6d0174a11e89b4f24172f78caefda60e08884618653816404c695d55d8f8fbfc  catalog.json
2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a  catalog-search-aliases.json
227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea  model/checkpoint_best.ckpt
f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c  model/configuration.yaml
5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349  code/models/clews.py
5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5  code/lib/tensor_ops.py
b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434  code/lib/layers.py
HASHES
        )
        ;;
    clews-127)
        FILE_HASHES=$(cat <<'HASHES'
ce5221e1aed8001321ef8465fc4788a2c7fd3c074afc52b5fe50decb1207ffe1  references.npz
682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2  catalog.json
2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a  catalog-search-aliases.json
227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea  model/checkpoint_best.ckpt
f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c  model/configuration.yaml
5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349  code/models/clews.py
5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5  code/lib/tensor_ops.py
b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434  code/lib/layers.py
HASHES
        )
        ;;
    clews-129)
        FILE_HASHES=$(cat <<'HASHES'
f4ef9d80bc9a130302cf19812bc7b39056f97fca92b218d48de60aa12abf6372  references.npz
29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d  catalog.json
2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a  catalog-search-aliases.json
227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea  model/checkpoint_best.ckpt
f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c  model/configuration.yaml
5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349  code/models/clews.py
5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5  code/lib/tensor_ops.py
b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434  code/lib/layers.py
HASHES
        )
        ;;
    clews-140)
        FILE_HASHES=$(cat <<'HASHES'
e31752c781ecee04ebd11d306d3d2db6af1a29e8bdcbb7dfe69ab16f4c370bfa  references.npz
5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095  catalog.json
2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a  catalog-search-aliases.json
227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea  model/checkpoint_best.ckpt
f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c  model/configuration.yaml
5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349  code/models/clews.py
5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5  code/lib/tensor_ops.py
b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434  code/lib/layers.py
HASHES
        )
        ;;
esac
readonly FILE_HASHES

verify() (
    cd "$1" || return 1
    sha256sum --strict --check <<< "$FILE_HASHES" || return 1
    [[ $(find code -type f | wc -l) -eq 3 ]] || {
        echo "unexpected files in model code" >&2
        return 1
    }
)

verify "$1" || exit 1
staging=$(cd "$1" && pwd)
base="$TRACKSYNC_STATE_DIR/recognition"
new="$base/.${name}.new"
destination="$base/$name"
previous="$base/${name}.previous"
owner=${INSTALL_OWNER-root:10001}
if [[ -e "$new" || -L "$new" ]]; then
    echo "installation staging already exists: $new" >&2
    exit 1
fi
mkdir -p "$new"
while read -r _ relative; do
    mkdir -p "$(dirname "$new/$relative")"
    cp -- "$staging/$relative" "$new/$relative"
done <<< "$FILE_HASHES"
if [[ -n "$owner" ]]; then
    chmod 0750 "$base"
    find "$new" -type d -exec chmod 0750 {} +
    find "$new" -type f -exec chmod 0640 {} +
    chown -R "$owner" "$new"
fi
verify "$new" || exit 1
if [[ -e "$destination" || -L "$destination" ]]; then
    if [[ -e "$previous" || -L "$previous" ]]; then
        rm -rf -- "$previous"
    fi
    mv -T -- "$destination" "$previous"
fi
mv -T -- "$new" "$destination"
echo "installed $destination"
