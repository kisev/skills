# Task Baseline

The task baseline is what the review measures the implementation against. It
comes from GitLab and, when one question was asked, the human's answer; it is
taken as given.

## Sources

- the linked issues that the merge request closes: title, description, labels,
  and state;
- the merge request description;
- the diff and changed files in the merge request;
- the human's answers to the one question, when one was asked.

The baseline records the goal, the acceptance criteria, the constraints, and
the open questions. The goal is the central question: does this change solve
the task it was made for?

Never read or assess an OpenSpec change, a specification repository, or a
planning document: OpenSpec is out of scope.

## Derivation, not confirmation

The baseline is derived, recorded, and taken as given; the human is not asked to
approve it. It is stated in one or two lines at the top of the runbook's Task
fulfillment section, in the merge request's own terms, so the reader sees what
the verdict measures.

A question is allowed only when the goal cannot be established from the
collected context at all, or the merge request statement contradicts the diff in
a way that changes the verdict. It is then one short question naming the
missing fact or the contradiction and its two readings; until it is answered
the goal is recorded as unknown and the fulfillment verdict cannot be `solved`.
The review never asks the human to restate acceptance criteria the merge request
already gives, and never asks them to confirm a checklist.

## Doubts

A gap or contradiction in the task statement is recorded as a doubt, separately
from code findings:

- the ambiguity;
- the possible readings;
- who decides.

The review does not re-plan the task, rewrite the acceptance criteria, or author
a specification. The doubt is reported as a question for the human.

## Collection facts

The baseline may cite collected facts: linked issues, CI status, and unresolved
discussions. A failed collection leaves the corresponding fact unknown, not
empty.
