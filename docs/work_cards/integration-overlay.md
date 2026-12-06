Task:            Apply the integration overlay to current main without replacing newer teammate-owned component code.
Owner / branch:  Dip, integration/demo-ready
Contract refs:   Sections 1–6 and 9; V23-01 and V23-02
Files touched:   README.md, pyproject.toml, requirements*.txt, docs/*, frontend/*, examples/*, src/shrinkhala_audit/*, src/shrinkhala_pipeline/*, src/shrinkhala_blockchain/*, src/shrinkhala_gateway/chain.py, src/shrinkhala_gateway/integration_models.py, src/shrinkhala_detection/__init__.py, tests/*, supabase/migrations/*
Acceptance test: `python -m pytest -q`; `node frontend/test_audit.js`; `python examples/demo_pipeline.py`; Anvil test after deploy; scenario 2 with Lisa's real C
Demo relevance: Shows A→B→C rollback→D accountability→E audit and frontend timeline while labelling stand-ins and synthetic corroboration.
Novelty tie-in: N1, N2, N3, N6 only after supporting measurements exist; otherwise none.
Risks: Shared-contract mismatch, D package replacement, public anon read policy, unverified real dataset, Anvil/Supabase credentials and second-signal placeholder.
