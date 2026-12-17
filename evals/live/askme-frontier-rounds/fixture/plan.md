# Import worker plan

We are replacing the invoice import in `worker/import.py`.

Known facts: the worker runs Python 3.12. The existing endpoint `/import`
stays synchronous for files up to 5000 rows.

Open decisions:

- Whether imports run in the background or stay synchronous. This controls
  which follow-up questions matter: if imports run in the background, choosing
  a queue service is required; if synchronous, no queue is needed.
- The API version prefix for the new endpoint (`v1` or `v2`), independent of
  background processing.
- Whether to log skipped rows as warnings or as a single summary line, also
  independent of background processing.

The agent recommends background processing, but the user has not chosen it.
