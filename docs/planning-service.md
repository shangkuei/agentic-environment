# Planning service target and operating boundary

The planning-tool repository owns SQLite/Web application code and snapshot tooling. This environment repository owns headless service configuration. `config/planning/service.json` records the provisional laptop-loopback target. The permanent host, TLS origin, secret store and production service installation remain to be selected under `planning-cutover`.

Generate reviewable launchd and systemd files without installing or starting them:

```sh
python3 scripts/planning-service-render.py --source "/absolute/planning-checkout" --state "/absolute/private-state" --output .runs/planning-service-NEW
```

The source checkout's `scripts/serve-self-hosted.mjs` uses Node >=22.16, persistent `planning.sqlite`, a separate owned `access.key` file with mode 0600, loopback binding and rehearsal mode. State directories should be owned by the service user with mode 0700. The renderer does not create a key or copy Sites credentials. Supply a new target credential through its owning secret store; never reuse the hosted service token at another origin.

Launchd uses a system-daemon template with an explicit non-root service user, RunAtLoad and failure restart. Systemd uses the same explicit user/environment and Restart=on-failure. Installing either is a later reviewed privileged operation. An isolated child-process crash/restart test is evidence for application persistence, not proof that either OS service has been installed or that fleet/network access works.

The application docs describe complete backup/export, refusal to overwrite existing databases, restore reconciliation, write-pause fencing and cutover/rollback. Keep full snapshots and databases outside Git in private runtime storage. Actual source write pause, final export, client switching, sole-writer activation and preservation of post-cutover writes belong to the cutover ticket, after migration rehearsal and participating-host access checks pass. No full-fleet enrollment is assumed for the first chosen host.
