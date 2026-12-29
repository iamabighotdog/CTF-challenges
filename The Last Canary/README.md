# The Last Canary

**Category:** Reverse Engineering · **Difficulty:** Medium

A quarantined loader was recovered with a process triage log and a network capture. It never contacted a real server and performs no persistence, file encryption, or destructive action. Treat the executable as an inert specimen and recover the flag from the staged payload carried inside the capture.

Files:

- `original/specimen.exe` — x64 specimen containing the relay unwrap and stage verification logic
- `original/relay.pcapng` — offline PCAPNG with background traffic and two outbound binary uploads: a wrapped session block and an encrypted collection file carrying metadata, triage events, the stage key, and encrypted stage

Recover the flag in the form `flag{...}`. The specimen has no embedded host, task, triage, report, or stage data and performs no network activity. The PCAP is the only source of those records. Its command-line modes only validate a session block or a stage file extracted by the analyst; solving does not require executing the sample.
