# Agent protocol

Adapters expose capabilities, assignment submission, session identity, process status where available, cancellation where supported, handoff retrieval, error classification, and usage interruption reporting. The mock adapter is automated for tests; manual packets are the fallback when no documented provider integration is available.

No adapter may scrape consumer interfaces or claim undocumented session launching.
