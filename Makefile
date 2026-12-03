# pflow-openzeppelin: pflow nets as the spec for OpenZeppelin's stateful contracts.
export PATH := $(HOME)/.foundry/bin:$(PATH)
CONTRACTS := $(shell cat contracts.txt)
GENERATED := $(foreach c,$(CONTRACTS),$(wildcard adapters/$(c).json))
NAMES := $(basename $(notdir $(GENERATED)))

.PHONY: all import gen explore nets build test mutants check-gen check-explore lean clean
all: gen test

import:           ## re-slice nets + conformance from ../pflow-rs
	python3 tools/import_pflow.py

AUTHORED := TimelockController VestingWallet PaymentSplitter Governor

nets:             ## the nets pflow-rs does not ship, from their authoring scripts (tools/nets/*.py)
	cd tools/nets && for s in timelock vesting splitter governor; do python3 $$s.py; done

explore: nets     ## bounded-reachability traces + P-invariants for those nets, with pflow-rs's own explorer (tools/explore)
	cd tools/explore && cargo build --release
	for n in $(AUTHORED); do tools/explore/target/release/pflow-oz-explore $$n; done

gen:              ## adapters + conformance -> test/generated/*.t.sol, docs/divergences/*.md, mutants/support/*
	python3 tools/gen_trace_tests.py $(NAMES)
	python3 tools/mk_timelock_mutants.py && python3 tools/mk_vesting_mutants.py && python3 tools/mk_splitter_mutants.py && python3 tools/mk_governor_mutants.py
	python3 tools/export_graph.py
	python3 tools/gen_docs.py

check-gen: gen    ## generated files are committed and current
	git diff --exit-code -- test/generated docs mutants/support graph

check-explore: explore  ## the committed nets and conformance are what the authoring scripts and the explorer produce
	git diff --exit-code -- nets conformance

build:
	forge build

test: gen         ## conformance traces replayed on real OpenZeppelin v5.1.0
	forge test

mutants: gen      ## every deliberate bug must be caught
	tools/mutants.sh

lean:             ## Lean proofs of the nets' invariants (lean/README.md): the model matches the nets, the proofs build, no sorry
	python3 tools/check_lean_model.py
	cd lean && lake build
	cd lean && lake env lean PflowOz/Axioms.lean | tee /dev/stderr | { ! grep -q sorryAx; }

clean:
	rm -rf out cache
