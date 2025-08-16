Prompts playbook

Purpose
- Capture the exact instructions/prompts required to reproduce each delivered feature (product or tech), alongside code.
- Every completed ticket must add a new entry here and reference the ticket and project item.

File naming
- YYYY-MM-DD-short-topic.txt (e.g., 2025-08-16-ci-cd-bootstrap.txt)

Required sections (free‑text is fine)
- Ticket: links to Issues/Project items
- Context: what was changed and why
- Preconditions: env/permissions/secrets
- Step-by-step instructions: exact prompts/commands/settings
- Validation: how we know it works
- Rollback: quick undo steps
- Notes: pitfalls and follow-ups

Process
- When a feature/epic is finished and tests pass:
  1) Add a new .txt entry here
  2) Link ticket(s) at the top
  3) Commit with the code PR
  4) Add a wiki entry with user-facing docs (link it in the prompt file)


