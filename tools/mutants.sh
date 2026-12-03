#!/usr/bin/env bash
# Mutation check: every Mutant* contract must make the generated conformance
# suite FAIL (a real test failure, not a compile error). A mutant that passes
# means the suite cannot see that bug.
#   tools/mutants.sh [NAME]      (NAME = ERC20, default: all mutants/*Mutants.t.sol)
set -u
cd "$(dirname "$0")/.."
export PATH="$HOME/.foundry/bin:$PATH"
bad=0; total=0; log=$(mktemp)
for f in mutants/${1:-*}Mutants.t.sol; do
  for m in $(grep -o '^contract Mutant[A-Za-z0-9]*' "$f" | awk '{print $2}'); do
    total=$((total+1))
    FOUNDRY_PROFILE=mutants forge test --match-contract "^$m\$" >"$log" 2>&1; rc=$?
    n=$(grep -c '^\[FAIL' "$log")
    if [ "$rc" -eq 0 ]; then
      echo "SURVIVED  $m   (suite did not notice)"; bad=$((bad+1))
    elif [ "$n" -eq 0 ]; then
      echo "ERROR     $m   (did not compile or run; not a kill)"; grep -m3 -A3 '^Error' "$log"; bad=$((bad+1))
    else
      echo "killed    $m   ($n traces fail)"
    fi
  done
done
# A control is a Mutant-shaped contract with NO seeded bug: it must pass. Without it a harness error
# (a file the profile cannot read, a bad constructor) fails every trace and every mutant looks killed.
for f in mutants/${1:-*}Mutants.t.sol; do
  for c in $(grep -o '^contract Control[A-Za-z0-9]*' "$f" | awk '{print $2}'); do
    FOUNDRY_PROFILE=mutants forge test --match-contract "^$c\$" >"$log" 2>&1 \
      && echo "control   $c   (unmodified, passes)" \
      || { echo "CONTROL FAILED  $c   (the harness is broken; the kills above mean nothing)"; grep -m3 '^\[FAIL' "$log"; bad=$((bad+1)); }
  done
done
rm -f "$log"
echo "$((total-bad))/$total mutants killed"
[ "$bad" -eq 0 ]
