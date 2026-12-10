# Backup and disaster recovery

## Scope and protection

Back up PostgreSQL, versioned source/static/config manifests, authorized repository state/receipts and the minimum private deployment configuration. Keep encryption keys and recovery credentials separate from backup archives. Model weights are reproducible from pinned manifests/digests; document whether retaining them improves recovery within the storage budget.

Use a consistent logical PostgreSQL dump or qualified physical/WAL backup process. Encrypt archives before off-host transfer, restrict permissions, define retention and monitor failed or stale backups. A local archive alone does not survive host loss. Keep at least one independently recoverable copy outside the server under operator control.

## Current backup schedule

| Item | Current practice |
|---|---|
| Database | Nightly logical PostgreSQL dump, encrypted on the host with a public key; the host cannot decrypt its own archives |
| Workspace files | Included in the nightly archive; the restore drill checks the file set is complete |
| Erasure log | Copied with the nightly archive (owner-readable only), so erasures can be replayed after any restore |
| Off-host copy | Pulled daily to separate storage under the maintainer's control; the decryption key is never stored on the host |
| Restore drill | Restores the newest archive into a throwaway, network-isolated database and compares every table's row count; latest drill: 30 tables and 1,156 rows equal, file archive complete |

## Restore drill

1. Stop admissions or declare the recovery point and accepted-write risk.
2. Restore into a new isolated database with separate migration/runtime roles.
3. Verify schema head, table counts and deterministic row hashes, not only command exit status.
4. Check sessions, tenant isolation, source permissions, artifacts, approvals, run events and delivery receipts.
5. Place the newest erasure log at the configured path and run `python -m app.manage reapply-erasures` before reopening; then reapply revocations and inspect uncertain external actions before retrying.
6. Restart services, exercise both workflows and verify public HTTPS behavior.
7. Record archive age, bytes, key recovery, elapsed restoration and final RPO/RTO.

Local and production qualification each restored all 21 ledger tables with exact row/hash equality from authenticated encrypted archives. The production archive is retained off-host with its key separately protected. Both completed workflow reports, artifact hashes and approval state were read back over HTTPS after the service restart. The timed controlled drill took 17.27 seconds from procedure setup through independent API/worker and HTTP readiness, with no accepted writes lost at its frozen recovery point. Nightly scheduled backups and restore drills have run since 2026-12-09. Isolated restores do not establish whole-host recovery or a continuously achieved RPO/RTO. Proposed initial RPO ≤24h/RTO ≤8h becomes an achieved statement only after measured operation. Future WAL/PITR and redundant infrastructure target RPO ≤15min/RTO ≤1h after qualification and approved funding.

Maintained by [Zahidul Islam](https://github.com/Zahidulislam2222). See the [documentation index](README.md) and [delivery roadmap](roadmap.md).
