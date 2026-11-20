# REST trigger patterns

## Endpoint anatomy

Default exposed URL pattern:

```text
https://<oic-host>/ic/api/integration/v1/flows/rest/<INTEGRATION_NAME>/<VERSION>
```

Relative resource URI is appended after that prefix. Template parameters use braces, e.g. `/admin/users/{user_id}`.

## Wizard pages that matter

- Basic Information: endpoint name, description, optional multi-resource/verb mode.
- Resource Configuration: operation name, relative URI, HTTP verb.
- Request Parameters: query parameters and template parameters.
- Request / Request Headers: payload schema and standard/custom headers.
- Response / Response Headers: response schema and headers.
- CORS: trigger only.
- Summary: generated cURL example.

Important: query and template parameters must be configured in the wizard to appear in the mapper. Parameters merely present in the URL do not appear automatically.

## Verbs

GET (no request payload), POST, PUT, DELETE (no request payload), PATCH. Oracle notes PATCH does not work with a non-SSL REST service.

## Multiple operations in one integration — pick action

- Enable **Select to configure multiple resources or verbs (maximum 11)**.
- Each operation becomes a different branch in a single integration.
- Combination of resource + verb is called an operation.
- Operations can be synchronous or asynchronous (async returns HTTP 202).
- Swagger shows all configured resources/verbs.
- Every operation needs business identifier tracking variables to activate.

This is why the 6 QSPARK write integrations use operations instead of a giant switch: every group has 2–10 operations, under the 11 limit.

## Switch action

- Switch takes the **first branch that evaluates to true**; other branches are ignored.
- It is single-threaded.
- Nested switches are supported.
- Add branches with Actions → Add; add conditions or groups of conditions.
- XPath 2.0 functions are supported; functions returning non-boolean values are not supported in route expressions.
- Use Switch only when a single operation needs internal branching (e.g. different DB package based on a payload value), not to emulate 30 REST endpoints.

## Security and transport

- REST trigger APIs are HTTPS and support Basic, OAuth token-based and JWT-based auth.
- Expose standard/custom request headers. QSPARK will send `X-QSPARK-Internal-Token` and `X-QSPARK-Actor-Id`.
- CORS is available on triggers. Flask server-to-server calls do not need it.
- Dynamic JSON in trigger payloads allows runtime keys not declared in the schema.
- Structured payloads over the service limit return HTTP 413.

## QSPARK mapping convention

| Flask call | OIC operation | Verb |
|---|---|---|
| `/api/bookings/hold` | `booking_hold` | POST |
| `/api/admin/users/{id}` update | `admin_user_update` | PUT |
| `/api/admin/users/{id}` delete | `admin_user_delete` | DELETE |
| `/api/admin/slots/{id}/control-status` | `admin_slot_control` | PATCH |

Compatibility aliases such as `/api/admin/qr/scan` and `/api/admin/master/*` map to the same operation and wrapper as their canonical route.
