# OIC Operation Config Template

Use this format whenever setting up an OIC REST operation (QSPARK V3). Fill placeholders per operation. When asked only for operation setup details, answer in the exact shape from section F.

## A. Trigger wizard (per operation)

### 1) Basic Info (integration-level, once)
- Starts with: `Application`
- Name / Identifier: `<INTEGRATION_NAME>`
- Version: `01.00.0000` (runtime `/1.0`)
- Description: `<one line>`
- Endpoint name (trigger): `<INTEGRATION_NAME>`
- ✅ Select to configure multiple resources or verbs (maximum 11) — when >1 op

### 2) Resource Configuration
| Field | Value |
|---|---|
| Operation name | `<op_name>` |
| What does this operation do? | `<one line>` |
| Relative resource URI | `<path, e.g. /bookings/{ref}/confirm>` |
| Action | `POST/PUT/PATCH/DELETE/GET` |
| Add and review parameters for this endpoint | ✅ only when the URI has `{param}` or the operation defines query params; not just because a custom header exists |
| Configure a request payload for this endpoint | ✅ if body |
| Configure this endpoint to receive the response | ✅ |
| Request Headers | **Custom** when `X-QSPARK-Actor-Id` needed |
| Response Headers | none unless required |
| CORS / Custom JWT Claims | unchecked |

### 3) Request Parameters
- **Template/path params:** add `{ref}`/`{id}` as string template params (NOT query params).
- **Query params:** only if operation defines them.
- Do not put `X-QSPARK-Actor-Id` here.

### 4) Request
- Payload format: **JSON Sample** | `<<< inline >>>`
- Sample: `<operation request JSON>`
- Allow Dynamic JSON: unchecked
- Media type: **JSON**

### 5) Request Headers (Custom)
| Header | Notes |
|---|---|
| `X-QSPARK-Actor-Id` | real active `QSPARK_USERS.user_id`; required by write wrappers |
| `X-QSPARK-Internal-Token` | optional; never hardcode value in docs/chat |

### 6) Response
- Payload format: **JSON Sample** | `<<< inline >>>`
- Media type: **JSON**
- **Write integrations (INT03/04/05/06/07/08):** envelope
```json
{"data":"<JSON string from wrapper P_JSON>"}
```
- **INT02 slot child exception:** flat wrapper, no `data` envelope.

## B. Canvas wiring (per operation)

Flow: `Trigger <op>` → `Map <op>_req` → `Invoke <op>` → `Map <op>_res` → `Reply`

### Map req (Trigger request → Invoke Execute)
Use `local-name()` XPaths (no hand-pasted nsNN prefixes).

| Invoke param | Map from |
|---|---|
| `p_dummy` | constant `0` |
| `p_actor_id` | header `X-QSPARK-Actor-Id` |
| `p_path` | JSON of path params, e.g. `{"ref":"<ref>"}` or `{}` |
| `p_payload` | raw request body; `{}` / empty when no body |
| `p_token` | header `X-QSPARK-Internal-Token` or blank |
| `p_json` | OUT only — do not map in |

Invoke: **Qspark Database** → `NOV_2026_BATCH.QSPARK_OIC_WRITE.<sp_*>` (or QSPARK ORDS for INT02).

### Map res (Invoke Execute Response → Trigger response)
| Source | Target |
|---|---|
| `Execute Response / P_JSON` (OUT CLOB) | `Response Wrapper / data` |

### Reply
Pass mapped `data` through. HTTP 200; business errors inside `data` string.

## C. Fault handling
Global fault handler: `{"code":500,"error":"..."}`. No stack traces/secrets. INT01 adds per-scope handlers (`get`, `book`).

Every fault handler also calls the shared CEH (org-provided, outside this project):
- `POST https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/INTEGRATION_CEH/COMMON_ERROR_HANDLER/1.0/ceh/QSPARK`
- Body: `{"errorCode":"ERR-1001","errorMessage":"<safe message>","user":"<actor>","instance_id":"<OIC instance id>"}` (`instance_id` required from V1.0.1).
- Expected response: `{"status":"SUCCESS","message":"Error logged"}`. Do not fail the flow if CEH is unavailable; still return the structured error.
- `{app-name}` is case-sensitive `QSPARK`. Logs: `select * from common_error_log;`.

## D. Verify
1. Validate → Save → Activate.
2. Postman: Basic auth (OIC service user), `X-QSPARK-Actor-Id: 1` (or real actor), body/path as needed.
3. Expect `{"data":"..."}` (or INT02 flat). Confirm DB side effect for writes.

## E. Known gotchas
- `items:[]` in response sample yields no mapper child fields — include one full item.
- Hand-pasted mapper XSLT can cause undeclared ns prefix faults; rebuild in Designer.
- Reply Map must source Invoke response, not trigger request.
- The generated sample has two `X-QSPARK-Actor-Id` nodes; a scalar `p_actor_id` needs `[1]` on the header path.
- Full repeatable flow: `11-verified-build-pattern.md`.
- INT02 activated prefix is `SLOTS_AVAILABLE`, not integration name.
- `/auth/me ` trailing-space path bug returns 404.
- Write wrappers commit; business failures still return JSON with `code/error`.

## F. Exact reply format for "give me operation details"

Use this shape verbatim when the user asks for the details to create an operation. Replace `<...>` placeholders; omit *Configure a request payload* for no-body operations.

````text
**Operation N — `<op_name>`**

**Basic Info**
- Operation name: `<op_name>`
- Description: `<one line>`
- URI: `<resource path with {param}>`
- Verb: `<VERB>`
- Tick: *Add and review parameters* (only when the URI has `{param}`), *Configure a request payload* (only when there is a body), *Configure this endpoint to receive the response*, **Custom** under *Configure Request Headers?*
- Leave response headers, CORS and JWT claims untouched.

**Request Parameters** — no query params. Template param `<param>` (string) auto-detected; leave it.

**Configure Request** — JSON Sample, inline:
```json
{<request sample>}
```
Media type `JSON`. Leave *Allow Dynamic JSON* and both multipart boxes unchecked.

**Configure Request Headers** — Add Custom:
- Name: `X-QSPARK-Actor-Id`
- Description: `QSPARK actor user id`

**Configure Response** — JSON Sample, inline:
```json
{"data":"sample"}
```
Media type `JSON`. Leave multipart boxes unchecked.

Click **Done** to add the operation, then give me the next one.

Skipped: invoke and maps. Risk: `<operation-specific risk>`.
````
