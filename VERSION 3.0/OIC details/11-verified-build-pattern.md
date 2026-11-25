# QSPARK OIC — verified operation build pattern

Status: distilled from INT05 and INT04 sessions, 25 Nov 2026. This is the repeatable flow for every write integration (`INT03`–`INT08`) whose trigger calls `QSPARK_OIC_WRITE` through `Qspark Database`.

## 1. Names (one branch per operation)

| Node | Name | Notes |
|---|---|---|
| Trigger Pick | `<op_name>` | Created in the REST trigger wizard |
| First Map | `<op_name>` | Pick → Map |
| Input Map | `invoke_sp_<wrapper_without_sp_>` | Map → Invoke; OIC shows "Map to invoke_sp_…" |
| Invoke | `invoke_sp_<wrapper_without_sp_>` | ATP adapter, `Qspark Database` |
| Response Map | `<op_name>` | Invoke → Pick; `OutputParameters/P_JSON → data` |

Example: operation `floor_update`, wrapper `sp_floor_update` → nodes `invoke_sp_floor_update` (input Map and Invoke), response Map `floor_update`.

All invokes: connection `Qspark Database`, schema `NOV_2026_BATCH`, package `QSPARK_OIC_WRITE`, procedure uppercase `SP_*`, synchronous. Never use `QSPARK WRITE TRIGGER` as an Invoke and never use `Qspark Database` as a Trigger for these flows.

## 2. Trigger wizard rules

- Application integration, `01.00.0000` (runtime `/1.0`), multiple resources/verbs ticked when there is more than one operation.
- Tick **Add and review parameters** **only** when the URI contains `{param}` (e.g. `{user_id}`, `{floor_id}`, `{slot_id}`, `{ref}`). No `{param}` → leave it unchecked.
- Tick **Configure a request payload** only for operations with a body. No-body DELETE/cancel operations omit it.
- Always tick **Configure this endpoint to receive the response**, set the response sample to `{"data":"sample"}`, media type `JSON`.
- Always add Custom header `X-QSPARK-Actor-Id` on **every** operation. OIC drops a header that is not declared on the operation; the wrapper then returns `{"data":"{\"code\":401,\"error\":\"Authentication required\"}"}`.
- Template parameter names must match the wrapper's path JSON keys (`user_id`, `floor_id`, `slot_id`, `ref`), not a generic `{id}`. The name is auto-detected; leave it as-is.

## 3. Input map XSLT skeleton

Generate the map in Designer first (drag `X-QSPARK-Actor-Id` onto `P_ACTOR_ID`) so OIC declares the correct `nsNN` prefix for that operation, then switch to Code and replace only the template body:

```xml
<xsl:template match="/" xml:id="id_11">
  <nstrgmpr:InputParameters xml:id="id_12">
    <nstrgmpr:P_DUMMY>0</nstrgmpr:P_DUMMY>
    <nstrgmpr:P_ACTOR_ID>
      <xsl:value-of select="/nssrcmpr:execute/nssrcmpr:HTTPHeaders/nsNN:CustomHTTPHeaders/nsNN:X-QSPARK-Actor-Id[1]"/>
    </nstrgmpr:P_ACTOR_ID>
    <nstrgmpr:P_PATH>{"key":"value"}</nstrgmpr:P_PATH>
    <nstrgmpr:P_PAYLOAD>
      <xsl:value-of select="concat('{&quot;field&quot;:&quot;', (/nssrcmpr:execute//*[local-name()='field' or local-name()='Field'])[1], '&quot;}')"/>
    </nstrgmpr:P_PAYLOAD>
    <nstrgmpr:P_TOKEN/>
  </nstrgmpr:InputParameters>
</xsl:template>
```

Rules:
- Keep the generated stylesheet root and all `xsl:param` lines. OIC marks them uneditable, including duplicate `self` params.
- `nsNN` is different per operation and is declared on that operation's stylesheet root. Reusing a prefix from another operation validates but yields NULL at runtime.
- **`[1]` on the header path is mandatory.** OIC's generated sample contains two `X-QSPARK-Actor-Id` nodes; a scalar target rejects a two-node result with `XPath expression failed to execute`.
- Use `local-name()` with capitalised alternatives for body fields; never paste raw `<`/`>` into XSLT text — use `&quot;` and `&amp;`.
- `P_PATH` is a JSON string of the path params, or `{}` when there are none. `P_PAYLOAD` is a JSON string of the body, or `{}` when there is no body. `P_TOKEN` is blank for integrations that do not require the internal token.
- Remove duplicate target elements (for example a trailing empty `<nstrgmpr:P_ACTOR_ID/>`) before Validate.

## 4. Response map

One mapping only: `OutputParameters/P_JSON → Response Wrapper/data`. An unconfigured response map gives HTTP 200 with an empty body.

## 5. Verify template (per operation)

After Validate → Save → Activate:

**OIC Test console** — Test → `<op_name>` → enter each template parameter → Headers `X-QSPARK-Actor-Id: 1`, `Content-Type: application/json` when there is a body → body → Send. The Test console does **not** auto-send custom headers.

**Postman** — verb and URL `.../ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/<INTEGRATION_NAME>/1.0<resource>`; Basic auth (OIC service user); same headers and body. No-body operations send no body and no `Content-Type`.

Expected: HTTP 200 with `{"data":"<wrapper JSON string>"}`. Business errors stay inside `data`.

For a map-only Test panel: click **Generate inputs** before **Execute**; an empty Source field causes `XPath expression failed to execute` even when the XSLT is correct.

## 6. Gotchas proven in INT05/INT04

- `Stored procedure not selected` on the Invoke gives a misleading fault; reselect schema/package/procedure before testing the integration.
- An edited trigger resets its input map to `Map (Unconfigured)` with only `P_ACTOR_ID`; rebuild all five params.
- Hardcoded `P_PATH` values in the test maps must be replaced before production use.
- Money-moving operations (`super_user_wallet_adjust`, `super_booking_cancel`) need a throwaway user/booking and a reversal.
- GET stays on ORDS except the `INT02` child; all these write flows go through OIC.

## 7. Status

INT05 `QSPARK_ADMIN_CONFIG_V1` — all 6 operations verified 25 Nov 2026.
INT04 `QSPARK_SUPER_ADMIN_INFRA_V1` — `super_user_wallet_adjust`, `floor_create`, `floor_update`, `floor_delete` verified 25 Nov 2026; remaining 6 in progress.
