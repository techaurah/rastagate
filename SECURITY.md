# Security

RastaGate is a local, read-only scanner. It makes no network calls, executes nothing from the scanned tree, and never modifies scanned files.

If you find a way for a scanned repository to make it execute code, follow a symlink outside the tree in a harmful way, or crash in a way that hides findings, please open a GitHub issue with a minimal synthetic example and no real secrets.
