#!/usr/bin/env bash
# Mutation check: every Mutant* contract must make the generated conformance
# suite FAIL. A mutant that passes means the suite cannot see that bug.
#   tools/mutants.sh [NAME]      (NAME = ERC20, default all test/mutants/*Mutants.t.sol)
set -u
cd "$(dirname "$0")/.."
export PATH="$HOME/.foundry/bin:$PATH"
bad=0; total=0
for f in test/mutants/${1:-*}Mutants.t.sol; do
  for m in $(grep -o '^contract Mutant[A-Za-z0-9]*' "$f" | awk '{print $2}'); do
    total=$((total+1))
    if forge test --match-contract "^$m\$" >/tmp/mut.$$ 2>&1; then
      echo "SURVIVED  $m   (suite did not notice)"; bad=$((bad+1))
    else
      n=$(grep -c '^\[FAIL' /tmp/mut.$$); echo "killed    $m   ($n traces fail)"
    fi
  done
done
rm -f /tmp/mut.$$
echo "$((total-bad))/$total mutants killed"
[ "$bad" -eq 0 ]
