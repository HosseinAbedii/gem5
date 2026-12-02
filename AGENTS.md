## Agent delegation

### Required model for direct subagents

Use the model ID of the current turn of the top-level chat (the root). Read it from the active run, or check `payload.model` in the `turn_context` record for that root chat and turn. On a resume or model switch, the current turn takes precedence over saved defaults and model names in earlier messages.

| Active root model | Required fields in every direct `spawn_agent` call |
| --- | --- |
| `gpt-6.2-astra` | `{"fork_turns": "none", "model": "gpt-6.2-sol", "reasoning_effort": "high"}` |
| `gpt-6.2-sol` | `{"fork_turns": "none", "model": "gpt-6-luna", "reasoning_effort": "max"}` |

Before sending each call, set all three fields from the matching row. Apply the same check to quick lookups, tests, retries, and replacement agents. If the root ID cannot be verified or the required fields cannot be supplied, handle that assignment in the current agent.

Use Luna Max only under a confirmed `gpt-6.2-sol` root. Pass the root model ID to any assistant that may delegate. A Sol assistant spawned by Astra still belongs to the `gpt-6.2-astra` root.

Percentages below refer to the estimated effort for the whole task, with all assistants counted together. The lead owns the result and resolves dependencies between assignments.

### Work allocation for an Astra root

- Aim for 40% of the effort by Astra and 60% by assistants.
- Astra sets the goal and acceptance criteria, makes architecture decisions, breaks the work into scoped assignments, and coordinates their order and integration.
- Delegate the remaining execution to Sol. For example, assign implementation of a component against an agreed interface, a scoped investigation, or writing regression tests. Each assistant checks its own changes and reports the result.
- Astra reviews the combined changes, performs final testing, and verifies the result against the acceptance criteria before completion.

### Work allocation for a Sol 6.2 root

- Aim for 80% of the effort by Sol and 20% by assistants.
- Sol sets the goal, makes architecture decisions, and performs the main investigation and implementation itself. It also integrates the changes, reviews them, and performs final testing.
- Delegate only small, self-contained tasks to Luna, such as locating callers of a function, making a narrowly specified edit, or adding a test case with a known expected result.

### Assigning work

Give each assistant the context it needs, its scope, its expected output, and a way to verify completion. Give concurrent editors distinct ownership of files or components. Use the percentages to guide meaningful assignments, allowing for task size and dependencies.
