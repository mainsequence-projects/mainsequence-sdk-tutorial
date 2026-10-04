# Pinned Command Center SDK contracts

The `contracts/` directory is copied byte-for-byte from:

- repository: `mainsequence-projects/command-center-sdk`
- Git commit: `14bddb3ed97bebecb4d25a832fa705f2b8e610ec`
- package: `@dev-mainsequence/command-center-sdk`

The tutorial provider implements these exact manifest entries:

- `command-center.adapter_from_api.discovery@v1`
- `core.tabular_frame@v1`

Update this bundle only after testing the tutorial API and the Command Center Backend Proxy flow
against a released tutorial API with one new exact SDK commit. The local direct-debug flow cannot
prove it: the API requires a verified caller on every route and Debug Direct sends none. Never
silently follow a moving branch.
