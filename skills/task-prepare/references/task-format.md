# Compact task format

This is the default shape for every task and issue description `task-prepare`
writes. Use section names in the language of the latest user request; the English
names below are the default labels when English is the request language.

## Title

Write an action with a result in about 60–80 characters: a concise imperative
or outcome that a reader can recognize in a list. Do not use a vague topic
label or repeat the issue body.

## Body

Write about 80–160 words in total, with these sections:

- **Problem and why**: one or two sentences stating the
  observed problem or gap, the intended outcome, and a link to the source
  when one exists.
- **Do**: two to five concrete actions, each producing a
  verifiable result.
- **Done when**: two to four independent, observable
  acceptance criteria, each with its verification evidence.

Add optional sections only when they carry needed scope:

- **Out of scope** — what this task deliberately leaves
  untouched.
- **Dependencies** or **Blockers** — an observed
  prerequisite or a concrete impediment, never a guess.

Omit a separate `Verification` section when the done criteria
already state how each result is observed. Keep internal risks, assumptions,
semantic-assessment notes, and review details in the work item, not in the
published issue description.

## Expansion on request

After the user reviews the runbook, they may ask to expand one specific task.
Add only the requested detail to that task, keep the other tasks unchanged,
and regenerate the runbook from the saved `task-publication.json` input in the
same slot so the previous body moves to history.
