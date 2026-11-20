# Glossary and gotchas

## Glossary

| Term | Plain meaning |
|---|---|
| Pick action | One REST trigger with multiple operation branches. Max 11 operations. |
| Operation | Resource URI + HTTP verb pair inside a REST trigger. |
| Switch | Routing node; first true branch wins; single-threaded; nested switches allowed. |
| Global endpoint | `/ic/api/integration/v1/flows/rest/<INTEGRATION>/<VERSION>` |
| Project endpoint | `/ic/api/integration/v1/flows/rest/project/<INTEGRATION>/<VERSION>` |
| Business identifier | Runtime-tracked payload field required on every pick-action operation. |
| Trigger | Inbound adapter that starts an integration. |
| Invoke | Outbound adapter call to another system/database. |
| Wrapper procedure | DB procedure written only to give OIC a clean IN/OUT contract. |

## Limits and gotchas

- Max **11** operations per multi-resource REST trigger. Our largest write integration has 10.
- Max **200** integrations per project.
- REST query/template parameters must be configured in the wizard to appear in the mapper.
- GET and DELETE cannot carry a request payload in the REST Adapter wizard.
- PATCH does not work against a non-SSL REST service.
- Oversized structured requests/responses return HTTP 413.
- Switch expressions support XPath 2.0 functions, but route expressions only accept boolean-returning functions.
- Stored procedures with no parameters may not appear in the ATP wizard (18c+). Add a dummy IN parameter.
- Boolean and `%rowtype` IN/OUT parameters are unsupported; wrap them.
- BLOB comes back as base64Binary; decode in mapping if needed.
- Raw SQL caveats: `IN`/`BETWEEN` with bind params unsupported; do concatenation in the mapper and pass the final value.
- Wallet/credential rotation requires deactivating dependent integrations first.
- AI creation of integrations works only inside a project, only in select regions, and automatic trigger/invoke configuration is not guaranteed. ATP auto-config supports invokes for table operations and stored procedures.

## Anti-patterns for QSPARK

- One OIC integration per table/view/procedure.
- Caller-supplied `actor_role` headers.
- SQL or business rules inside OIC switches.
- Using OWA_UTIL/HTP output directly; the OIC DB adapter cannot consume it.
- Replacing GETs with OIC now; CTO explicitly kept GETs on ORDS.
- Deleting ORDS or its handlers.
