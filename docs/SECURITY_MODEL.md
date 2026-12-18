# Security model

The harness treats repository content and agent instructions as untrusted input. It validates relative paths, rejects traversal, avoids unrestricted shell evaluation, minimizes subprocess environments, and keeps credentials out of arguments and standard evidence logs. Approved command manifests authorize harness operations but are not full OS sandboxes.

Residual risks include malicious approved scripts, compromised local accounts, and platform-specific filesystem behavior; production and credential access remain conservatively gated.
