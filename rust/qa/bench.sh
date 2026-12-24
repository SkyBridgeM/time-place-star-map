#!/bin/sh
# Run in repository root. Measure PDF construction separately from file writes.
set -eu
bin=rust/target/release/starmap-cli
dest=build/m1/bench
mkdir -p "$dest"
stat -f '%z bytes' "$bin"
otool -L "$bin"
for name in celestial celestial-pine folio oriental horizon meridian
do
    palette=original
    if [ "$name" = celestial-pine ]; then palette=pine; fi
    for count in 1 4
    do
        log="$dest/$name-$count.log"
        /usr/bin/time -l "$bin" export rust/qa/sydney.json --edition "${name%-pine}" \
          --palette "$palette" --format pdf --out "$dest/$name-$count.pdf" \
          --repeat "$count" 2>"$log"
        echo "$name x$count"
        grep -E 'export_ms|maximum resident| real ' "$log"
    done
    cmp "$dest/$name-1.pdf" "$dest/$name-4.pdf"
done
