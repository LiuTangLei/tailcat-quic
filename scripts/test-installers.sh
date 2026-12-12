#!/bin/sh
# Check release preparation in an isolated local repository. No tags or uploads.
set -eu
export GOWORK=off
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
go build -mod=readonly -o "$tmp/check" scripts/check-installers.go
mkdir -p "$tmp/source/install"
cp go.mod install.sh install.ps1 "$tmp/source/"
cp install/go.mod install/main.go "$tmp/source/install/"
cd "$tmp/source"
git init -q
commit() {
    git add .
    git -c user.name=Test -c user.email=test@example.invalid -c commit.gpgSign=false commit -qm fixture
}
tag=$(sed -n 's/^const version = "\(.*\)"$/\1/p' install/main.go)
# BSD users must see the exact fork revision even when Go prefers an older build.
mkdir "$tmp/bin"
printf '%s\n' '#!/bin/sh' 'echo FreeBSD' > "$tmp/bin/uname"
chmod +x "$tmp/bin/uname"
if PATH="$tmp/bin:$PATH" TAILCAT_VERSION= sh install.sh > "$tmp/result" 2>&1; then
    echo 'FreeBSD should direct users to the source installer' >&2
    exit 1
fi
grep -F "go run github.com/LiuTangLei/tailcat-quic/install@$tag" "$tmp/result"
check() { "$tmp/check" -version "$tag" "$@"; }
reject() {
    if check > "$tmp/result" 2>&1; then
        echo 'Invalid installer passed release checks' >&2
        exit 1
    fi
    grep -F "$1 at " "$tmp/result"
}

commit
sum=$(check -print-sum)
reject install/main.go  # the fixture has a different source tree
sed "s|^const sourceSum = .*|const sourceSum = \"$sum\"|" install/main.go > "$tmp/main.go"
cp "$tmp/main.go" install/main.go
commit
check
good=$(git rev-parse HEAD)
for file in install.sh install.ps1 install/main.go; do
    sed "s/$tag/v0.0.0-quic/g" "$file" > "$tmp/old"
    cp "$tmp/old" "$file"
    commit
    reject "$file"
    git restore --source="$good" -- "$file"
done
echo 'changed application' > README.md
commit
reject install/main.go
check -revision "$good"  # verify the actual release revision, independent of HEAD
