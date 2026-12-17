# Source notes

The release pipeline currently loses the changelog entry when a component MR is
squashed. The maintainer asked for a focused fix in the release helper.

Agreed outcome: the helper derives the changelog item from the merged MR
description and keeps the entry when squash is used.

A developer should:

- read the merged component MR description from the exact range;
- keep the existing fallback for direct commits;
- add a regression test for a squashed component MR.

Done when:

- a squashed component MR still produces its changelog entry;
- direct commits still produce their entry;
- the regression test runs in the existing suite.

Internal notes for the preparer (not for the issue text): risk is low; assumption
is that the fixture has one merged MR; the semantic assessment is feasible; the
verification section can repeat the tests; implementation details are local.
