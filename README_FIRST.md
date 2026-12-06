# Shrinkhala integration-ready bundle

This is a guarded overlay, not a full replacement repository. It is built for the observed `main` commit `cab0717f154cc0d471e088d84a8af899c1134d66` (5 Dec 2026).

1. Create a clean `integration/demo-ready` branch from the latest `origin/main`.
2. Extract this ZIP outside the repository.
3. Run `python apply_integration.py --repo /path/to/Shrinkhala --dry-run`. Continue only if every safety check passes.
4. Run the same command again without `--dry-run` to apply the overlay.
5. Inspect `git status` and `git diff` before committing.
5. Follow `overlay/INTEGRATION_STEPS.md` and `overlay/docs/TEAM_CHECKLIST.md`.

The script refuses a mismatched base or changed protected files. It creates an external backup first. It does not copy the old ZIP's Component A files over GitHub's current A implementation. It preserves B's current public files and adds an isolated integration adapter. It preserves C's `component_c.py` and adds only its package wrapper. It intentionally replaces the legacy D package with the updated flattened D package on the integration branch, after a tree-hash check and backup.

Important: this bundle does not claim that the full suite, live Supabase, `py-solc-x` deployment, real-dataset evaluation or clean-machine demo has passed. Those remain checklist gates. See `overlay/docs/SOURCE_PRESERVATION.md` for every preserved versus intentionally replaced area, and use the fresh-context Goldfish packets before merging schema/integration changes.
