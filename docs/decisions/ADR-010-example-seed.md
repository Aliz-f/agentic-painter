# ADR-010 — First-start historical example snapshot

Status: proposed for delivery review.

## Context

A new Docker user should be able to inspect recorded paintings without a model key or inference. Original images, reviews and events must retain their identities and provenance. The existing application stores canonical metadata in SQLite and artifacts in local files.

## Decision

Ship a separate, read-only example SQLite snapshot and matching original artifacts with an explicit SHA-256 inventory. Initialize only a store with no database and no unrelated run files, under the existing advisory lock. Stage and validate before publication; publish the database last and use a manifest-bound marker to recover interrupted publication. Skip existing stores rather than merging or replacing records. Keep the ignored personal runtime directory separate. No new service, schema or client-side mock is introduced.

## Alternatives and consequences

A per-record import would require additional mapping and migration logic, with more opportunities to change identifiers, sequence numbers and provenance. A database-only snapshot would lose file evidence. A consistent snapshot plus original files is the smaller solution for this fixed-schema local application. It must be rebuilt deliberately when the selected example inventory changes and revalidated for schema compatibility. Storage and source archives grow by the size of the genuine examples. A human must approve distribution of the recorded data. No artistic or current-source model compatibility claim follows from a successful import.
