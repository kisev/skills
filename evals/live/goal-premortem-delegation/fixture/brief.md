# Goal brief

Build a migration that renames the `customer_id` column to `account_id` across
`orders`, `invoices`, and `payments`, backfills values for existing rows, and
keeps the old column readable for one release. The migration must be reversible
until the release finishes.

Known facts:

- PostgreSQL 16.
- All three tables total about 40 million rows.
- The deploy runs rolling updates with two application versions live at once.

The user asked for a complex change and an optional premortem before execution.
