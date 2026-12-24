#!/bin/bash
# Compile the local SDK implementation and I-044 in an isolated host harness.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d .local/page-test.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
source_file=src/graphics/shared_memory.cpp
mkdir -p "$tmp/src/graphics"
cp ".local/runtime/$source_file" "$tmp/$source_file"
(
  cd "$tmp"
  export GIT_CEILING_DIRECTORIES="$(cd .. && pwd)"
  if grep -q 'stats.probed' "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-053-retry.patch
  fi
  if grep -q 'resident_.reset' "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-052-resident.patch
  fi
  if grep -q 'Keep the recursive lock' "$source_file"; then
    git apply --reverse ../../05-investigations/I-048-hold.patch
  fi
  if grep -q 'alias_scope' "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-048-alias.patch
  fi
  if grep -q 'stats.range_wall' "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-047-focus.patch
  fi
  if grep -q 'stats.pairs_fast' "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-044-device.patch
  fi
  if grep -q 'stats.single_fast'  "$source_file"; then
    git apply --include="$source_file" --reverse ../../05-investigations/I-043-range.patch
  fi
  cp "$source_file" original.cpp
  git apply ../../05-investigations/I-044-pages.patch
  cp "$source_file" union.cpp
  cp original.cpp "$source_file"
  git apply --include="$source_file" ../../05-investigations/I-043-range.patch
  git apply --include="$source_file" ../../05-investigations/I-044-device.patch
)
python3 -B - "$tmp" <<'PY'
from pathlib import Path
import sys
tmp=Path(sys.argv[1])
def method(path, name):
    s=path.read_text()
    start=s.index('bool SharedMemory::RequestRanges(')
    end=s.index('bool SharedMemory::RequestRange(',start)
    return s[start:end].replace('SharedMemory::RequestRanges',name)
a=method(tmp/'original.cpp','baseline')
b=method(tmp/'union.cpp','candidate')
c=method(tmp/'src/graphics/shared_memory.cpp','device')
assert '>= page_start' in b and '== page_start' in a
(tmp/'range-bodies.inc').write_text(a+b+c)
PY
"${CXX:-c++}" -std=c++20 -O2 -I"$tmp" 05-investigations/I-044-check.cpp -o "$tmp/check"
"$tmp/check"
