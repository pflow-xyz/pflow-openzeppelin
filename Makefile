# pflow-openzeppelin: pflow nets as the spec for OpenZeppelin's stateful contracts.
export PATH := $(HOME)/.foundry/bin:$(PATH)
CONTRACTS := $(shell cat contracts.txt)
GENERATED := $(foreach c,$(CONTRACTS),$(wildcard adapters/$(c).json))
NAMES := $(basename $(notdir $(GENERATED)))

.PHONY: all import gen build test mutants check-gen lean clean
all: gen test

import:           ## re-slice nets + conformance from ../pflow-rs
	python3 tools/import_pflow.py

gen:              ## adapters + conformance -> test/generated/*.t.sol, docs/divergences/*.md
	python3 tools/gen_trace_tests.py $(NAMES)

check-gen: gen    ## generated files are committed and current
	git diff --exit-code -- test/generated docs/divergences

build:
	forge build

test: gen         ## conformance traces replayed on real OpenZeppelin v5.1.0
	forge test

mutants: gen      ## every deliberate bug must be caught
	tools/mutants.sh

lean:             ## Lean proofs of the nets' invariants (see lean/README.md)
	cd lean && lake build

clean:
	rm -rf out cache
