---
tags: [guide, openspec]
---
# OpenSpec

## What it is
OpenSpec is a workflow for planning a change before you code it. Each change has four files: proposal, design, specs and tasks. The schema here is `spec-driven`.

## Where things are
```text
openspec/
  config.yaml            # project rules and guidance for agents
  specs/                 # current main specs (empty today)
  changes/<name>/
    proposal.md          # why, what changes, impact, out of scope
    design.md            # context, decisions, risks, migration plan
    specs/<area>/<capability>/spec.md   # requirements and scenarios
    tasks.md             # checklist, one line per task
```

## Commands
```sh
openspec list --json                         # all changes with task counts
openspec status --change <name> --json       # which artifacts are done
openspec instructions apply --change <name> --json   # tasks and what to read
openspec validate <name>                     # check the change files
```

## Slash commands in an agent session
`/opsx-propose`, `/opsx-explore`, `/opsx-apply`, `/opsx-update`, `/opsx-sync`, `/opsx-archive`. The prompts are in `.github/prompts/` and `.claude/commands/`.

## Normal flow
1. Propose: write the four files.
2. Apply: do the tasks. Tick each box (`- [x]`) when the behaviour is verified.
3. Update the artifacts if the design changes.
4. Update the docs, the guides and the Obsidian notes.
5. Archive when all tasks are done.

## Rules for this repository
`openspec/config.yaml` tells agents to document every change, keep committed files free of secrets and addresses, and end each task list with a documentation task.

## Open changes today
See [[Decision-Terraform-Rebuild]], [[Decision-AI-Sandbox-DSH]], [[Decision-Hermes-Agent]], [[Decision-Controller-Key-Model]], [[Decision-Rakazo-Agent-VM]].
