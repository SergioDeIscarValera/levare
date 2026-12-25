# Security

## Reporting

Do not open a public issue. Use [Report a vulnerability](https://github.com/SergioDeIscarValera/levare/security/advisories/new), in the Security tab, which reaches the maintainer in private. Say what you did, what happened and on which version. Only the latest release gets fixes.

## What it does with what it downloads

- Every library and Surge XT come from a fixed address and are checked against a SHA-256 kept in this repository. One that changed is refused.
- Archives are unpacked as data: nothing in them is run, nothing is written outside their folder, and links are dropped.
- sfizz is built from a fixed commit. Its build downloads its own dependencies, at the versions that commit names.
- Nothing asks for administrator rights, and nothing you make is sent anywhere.

## In scope

- A download that is used without matching its hash.
- A library, an SFZ or an audio file that writes outside its folder or runs code.

## Out of scope

- **A song file is Python.** `levare run` runs it with your rights: read one that is not yours before you run it.
- Faults of sfizz, Surge XT or FFmpeg themselves: tell their authors. If a version pinned here has one, that is in scope.
