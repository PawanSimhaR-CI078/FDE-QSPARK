# Build runbook — QSPARK V3 OIC writes

## You do in OIC

1. **Create project**
   - Projects → Add → Create → New project → Choose.
   - Name: `QSPARK_V3`; identifier defaults to uppercase.
   - Description: `QSPARK V3 write middleware (ORDS remains read path)`.

2. **Add connections**
   - Move or recreate `QSPARK DATABASE` as Invoke / Oracle ATP; upload wallet, set service name, test.
   - Rename `QSPARK GET TRIGGER` to `QSPARK_WRITE_TRIGGER`, or create `QSPARK WRITE TRIGGER` as REST Trigger; configure internal-token security and custom headers `X-QSPARK-Internal-Token`, `X-QSPARK-Actor-Id`.

3. **Create 6 application integrations** inside `QSPARK_V3` using names from `06-integration-map-revised.md`.

4. **Configure each REST trigger**
   - Drag `QSPARK WRITE TRIGGER` to the trigger lane.
   - Enable multi-resource/verb mode (max 11).
   - Add the operation rows from the map.
   - Configure template parameters such as `{id}` / `{ref}` and query params in the wizard so they appear in the mapper.
   - Set business identifier tracking variables for every operation.

5. **Configure each invoke**
   - Drag `QSPARK DATABASE` to Invoke.
   - Basic Info → **Invoke a Stored Procedure**.
   - Select schema `NOV_2026_BATCH`, package `QSPARK_OIC_WRITE`, procedure from map.
   - Map trigger params/body + actor id to IN params; map `p_json` to the REST response.

6. **Add fault handling**
   - Add global fault handling per integration.
   - Return `{"code":500,"error":"..."}` on unexpected errors; never leak stack traces or passwords.

7. **Activate**
   - Save, validate, activate.
   - Record the project endpoint URL for each integration in `06-integration-map-revised.md`.

## I do in the repo (after you switch agents / give endpoint URLs)

1. Generate `oracle/10_oic_write_wrappers.sql` with the 29 wrapper procedures.
2. Add an OIC write client beside `src/services/ords.py`.
3. Add `WRITE_BACKEND=OIC|ORDS` config, default `ORDS` until parity passes.
4. Route only state-changing Flask API calls through OIC; leave all GETs on ORDS.
5. Add parity checks: status + JSON body comparison for each write case.
6. Update `documents/markdown/api.md`, `deployment.md`, `test-results.md` and the V3 docs.

## Exit criteria

- All 6 integrations active in `QSPARK_V3`.
- 29 wrapper procedures VALID in Oracle.
- GETs still served by ORDS with unchanged responses.
- Writes return identical JSON/status shapes through OIC.
- ORDS objects untouched; backup log still clean.
