# Contracts

Rules that every module of `shop` follows. Code that breaks one of them is a bug, also when no test fails.

## Data

- Money is an integer number of cents. No calculation uses floating point.
- Timestamps are integer UTC epoch seconds and come from `shop.clock()`, never from the system clock.
- Counts and quantities are real integers: `True` and `"3"` are invalid.
- Order ids are never reused, also after an order row is deleted.

## Changes

- Invalid input raises `ValidationError`, an unknown id raises `NotFound`, and a state that forbids the action raises `Conflict`. In all three cases nothing is written.
- Each business change writes one `audit` row in the same transaction. A bulk action writes one row per transaction, not one per item.
- Each change of an order's status, and each payment back to the customer, adds one `outbox` event in the same transaction. The step to and from `paying` is internal and adds neither an event nor an audit row.
- Cancelling an order gives back its stock and its coupon use.

## Several processes

- Several processes use the same database file at the same time. A decision must not depend on a value that another process can change before the write.
- A caller never sees `database is locked` because two processes work at the same time.
- Never wait for something slow (the payment gateway, a file, a handler) inside a transaction: every other process waits, too.
- A write transaction changes at most 500 rows.

## Payment gateway

- Every call carries an idempotency key. A repeated key returns the first result and moves no money again.
- A `Declined` call moved no money. After a `GatewayTimeout`, or when the process dies during a call, the money may or may not have moved: only a call with the same key can tell.
- The gateway rejects an amount of zero.

## Reports

- A report day runs from midnight to midnight in the shop's time zone. Some days have 23 or 25 hours.
- An order counts on the day it was placed, also when it is cancelled later. The cancellation counts on the day of the cancellation.
- Each moment belongs to exactly one report day.
- Reports are cached. A cached report must equal a fresh one at any time, also after the shop's time zone setting changes.

## Schema changes

- Shops in production have database files of every released version. `PRAGMA user_version` holds the version of a file.
- A schema change is a new entry at the end of `MIGRATIONS`. Released entries are never edited.
- Opening a file runs the missing migrations. Each migration runs completely or leaves the file as it was, also when the process dies.
- Several processes may open an old or a new file at the same moment. All of them must succeed.
- A file with a higher version than the code knows is refused with `SchemaError` and not changed.
- A migration keeps everything that it is not meant to change.
- A new file and a migrated file have the same tables, columns, indexes, and triggers.
