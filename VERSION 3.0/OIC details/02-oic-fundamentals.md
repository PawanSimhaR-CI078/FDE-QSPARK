# OIC fundamentals — Oracle Integration 3

## Core building blocks

| Term | Meaning |
|---|---|
| Project | Container for integrations, connections, lookups and JavaScript libraries. Oracle recommends working inside projects. Max 200 integrations per project. |
| Integration | A flow with a trigger and one or more invokes/actions. |
| Connection | Reusable adapter configuration with a role: Trigger, Invoke, or both. |
| Adapter | The technology-specific driver: REST, Oracle ATP, File, etc. |
| Adapter Endpoint Configuration Wizard | The wizard used after dragging a connection into the canvas; chooses operation, resource URI, parameters, request/response shape. |
| Trigger | Starts the integration (inbound). REST Adapter trigger exposes an HTTPS endpoint. |
| Invoke | Calls an external system (outbound). ATP Adapter invoke calls SQL/stored procedures. |
| Mapper / Assign | Transforms payloads and sets variables. |
| Action | Logic node: Switch, For-each, Scope, Notify, Call, etc. |
| Business identifier | Payload field tracked at runtime in activity streams. |
| Activation | Publishes a version so it can be invoked. Project integrations get a project endpoint URL; global URL can be retained when moving standalone integrations. |

## Integration styles

| Style | Starts by | QSPARK use |
|---|---|---|
| Application | An adapter event or inbound request | **Use this.** REST trigger receives Flask calls. |
| Schedule | A clock/schedule | Not needed. |
| Event | Published/subscribed event | Not needed. |

Application integrations (formerly app-driven orchestration) support Switch actions, For-each, Assign, mappings, callbacks/end for async, and fault handling.

## Recommended development workflow (Oracle)

1. Create a project.
2. Create the integration inside it.
3. Create or reuse connections. One connection can be used by many integrations.
4. Drag trigger and invoke connections into the canvas; configure each with its wizard.
5. Map data between them.
6. Add lookups if systems represent the same value differently.
7. Upload JavaScript libraries if custom functions are needed.
8. Add business logic, email notifications, global fault handling and scope fault handlers.
9. Assign business identifiers for runtime tracking.
10. Schedule only if it is a schedule integration; otherwise activate and monitor.

## Runtime facts

- REST APIs exposed by the REST Adapter use HTTPS.
- Trigger security policies include Basic, OAuth token-based and JWT-based authentication.
- Incoming structured payloads over the configured limit return HTTP 413.
- Activation creates a versioned endpoint. When moving standalone integrations into a project, Oracle 26.10 can retain the old global endpoint URL and also create a new project endpoint URL.

## Relevant source pages

See `08-source-links.md`, sections `OIC fundamentals` and `Workflow`.
