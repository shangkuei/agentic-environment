# Offline release contract, version 1

This is a phase 0 preview, not an approved release, installer, activation plan or machine receipt. It does not replace the existing build or review commands. The initial manifest records public pins and ownership from the existing laptop and Mac Studio profiles. Linux and WSL are candidates only; their preview has no write destinations. A release must be reviewed and identified by its environment Git commit outside the manifest, so that the manifest does not reference its own commit.

`config/release/manifest-v1.json` contains context and skills revisions, the public lock digest, the selected skill blob, candidate profiles, capabilities and artifact verification information, symbolic destinations and ownership, permitted local overrides, exceptions and the previous release. A null previous release means none is recorded, not that rollback has been verified. The manifest alone does not establish that an artifact, version or host was actually observed. In particular, its initial exceptions list is empty.

## Run the preview

Supply the manifest path explicitly with `--manifest` and one JSON request on standard input. The command accepts only the regular `config/release/manifest-v1.json` file in its own checkout and refuses symlinked manifest path components. It reads no other input paths, network, home directory or machine state. Python isolated mode ignores Python-specific environment settings, and `-S` disables all site-package startup hooks. It prints sorted JSON to stdout; invalid inputs produce a nonzero status and a diagnostic on stderr without a partial plan. The caller must supply only public, non-sensitive data. Never provide private file contents or their hashes, credentials, account sessions or machine-local state.

For an entirely illustrative run, use:

```sh
python3 -I -S -B scripts/release-plan.py --manifest config/release/manifest-v1.json < fixtures/release-contract/request.json
```

The fixture's upstream values illustrate the comparison; they are not current observations. Supply the selected release's environment commit under `environmentRevision`, the target, and the skills revision and Git blob under `skill`. The command compares the latter two with the manifest but does not check Git status, a checkout's revision or compute a hash. Review the manifest and independently establish that the supplied facts match the selected source. The environment commit belongs to the release record, not the manifest inside it.

Set `operation` to `plan` or `diff`. Both require explicit `observed` and `upstream` mappings for each declared capability; use null when not observed. `plan` lists the selected profile, layer order, known capabilities, hypothetical write destinations and reserved ownership. It never writes those destinations. The layers are an explanation of precedence, not a Nix evaluation or an installer. The local `desktop:dock.show-recents` override changes only the preview's effective value; it never changes the live setting. The laptop preview includes the 12 declared trackpad values, while the Mac Studio preview has only the three shared desktop values. Unknown targets and override fields or values, duplicate destinations, empty owners, invalid dispositions or system scopes, unsupported schemas and mismatched skill revision or blob fail closed. Tests pin the reserved ownership in the committed manifest. Write destinations are selected by their declared system scope, independently of desktop layers.

`diff` additionally compares observed, approved and upstream values. `status` distinguishes unobserved, unresolved approved versions, unexpected drift, an explicitly recorded matching exception, an unobserved upstream, an upstream difference and a match. `upstreamStatus` independently reports newer, older, equivalent or matching dotted numeric versions; other unequal identifiers are unordered, not automatically newer. Neither a newer value nor a fixture exception authorizes an upgrade, downgrade or activation. An exception in an actual release must be reviewed separately; a fixture exception demonstrates formatting only.

The command's destination labels are a bounded preview of this phase, not a complete audit of parent directories, existing writers, synchronizers or real files. No deployment or ownership transfer may rely on it alone. Machine validation, rollback, skill loading and each real handover remain later work.
