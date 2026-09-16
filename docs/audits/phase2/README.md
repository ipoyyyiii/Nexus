# Phase 2 audit bundle

Status: `TEMPLATE_NOT_EVIDENCE`

This directory is the portable audit packet for the Phase 2 AI-native live
acceptance. The files are intentionally blank until a real provider, target,
and fresh session are run. Nothing in this scaffold is evidence of a pass.

## Files

- `AUDIT_PACKET.md` — human-readable decision packet.
- `result.json` — machine-readable run result and gate inputs.
- `environment.json` — reproducibility metadata without secrets.
- `commands.txt` — exact commands and configuration used.
- `evidence_manifest.json` — evidence/artifact inventory and hashes.
- `checksums.sha256.template` — checksum-generation template; the final run
  must generate `checksums.sha256`.

## Fill order after live acceptance

1. Capture the commit, tree state, environment, provider identity, target
   authorization, and exact commands.
2. Export redacted durable run data into `result.json` and list every artifact
   in `evidence_manifest.json`.
3. Keep gold labels outside Nexus runtime and outside this packet unless the
   evaluator explicitly permits a separate evaluator-only location.
4. Generate checksums only after all packet files are final.
5. Have an independent coding agent review this directory and recompute the
   gate from the artifacts, not from the chat transcript.

Never place API keys, bearer tokens, cookies, passwords, raw secrets, or
unredacted private data in this directory.
