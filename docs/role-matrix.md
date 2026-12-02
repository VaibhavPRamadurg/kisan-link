# Role matrix

Phase 0 does not enforce roles. No account can be created yet. This matrix is the contract Phase 1 will make executable on the server. Frontend hiding is not authorization.

Roles for the first release: `farmer`, `consumer`, and `admin`. One primary role per user unless a later decision says otherwise.

| Capability | Farmer | Consumer | Admin | Anonymous |
| --- | --- | --- | --- | --- |
| Read service health | yes | yes | yes | yes |
| Register and sign in as this role | yes | yes | no self-signup | no |
| Read or update own profile and addresses | yes | yes | yes, own account | no |
| Update another user's profile | no | no | yes, audited | no |
| Create and edit own listings | yes | no | no | no |
| Browse approved, available listings | yes | yes | yes | not in the first release |
| Read private farmer contact details on a listing | own listings | no | yes, operational need | no |
| Moderate a listing | no | no | yes, audited | no |
| Enter or import a price observation | no | no | yes, audited | no |
| Read a price with its provenance | yes | yes | yes | not in the first release |
| Submit a crop image | yes | no | no | no |
| Read own crop-identification result | yes | no | yes, support need | no |
| Place and pay for an order (simulated) | no | yes | no | no |
| View own sales or purchases | sales | purchases | both, operational | no |
| Assign a delivery batch | no | no | yes, audited | no |
| Read aggregate analytics | own activity only | own activity only | yes, defined aggregates | no |

Admin accounts are seeded for local development in Phase 1. That seed must refuse to run when `APP_ENV=production`.

An attempt to read or change another person's record returns `not_found` when the caller should not learn that the record exists, and `forbidden` when the caller already owns a related workflow and needs a clear refusal. The Phase 1 tests will name which case applies to each route.
