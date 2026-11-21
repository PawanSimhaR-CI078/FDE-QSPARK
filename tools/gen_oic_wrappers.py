"""Generate oracle/10_oic_write_wrappers.sql from the ORDS write handlers.

Single source of truth: oracle/08c_ords_writes.sql (+ login from 08d).
Each generated procedure keeps the ORDS business logic verbatim, with ORDS
response helpers redirected to a CLOB OUT parameter for the OIC ATP adapter.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "oracle" / "08c_ords_writes.sql"
AUTH = ROOT / "oracle" / "08d_ords_auth.sql"
OUT = ROOT / "oracle" / "10_oic_write_wrappers.sql"

PROC_NAMES = {
    ("api/bookings/hold", "POST"): "sp_booking_hold",
    ("api/bookings/:ref/confirm", "POST"): "sp_booking_confirm",
    ("api/bookings/:ref/cancel", "POST"): "sp_booking_cancel",
    ("api/qr/scan", "POST"): "sp_booking_qr_scan",
    ("api/admin/qr/scan", "POST"): "sp_admin_qr_scan",
    ("api/admin/users", "POST"): "sp_admin_user_create",
    ("api/admin/users/:user_id", "PUT"): "sp_admin_user_update",
    ("api/admin/users/:user_id", "DELETE"): "sp_admin_user_delete",
    ("api/admin/users/:user_id/wallet-adjustments", "POST"): "sp_admin_user_wallet_adjust",
    ("api/admin/slots/:slot_id/control-status", "PATCH"): "sp_admin_slot_control",
    ("api/admin/master/floors/:floor_id", "PUT"): "sp_admin_floor_update",
    ("api/admin/master/slots/:slot_id/status", "PUT"): "sp_admin_slot_status",
    ("api/admin/cancellation-rules", "POST"): "sp_rule_create",
    ("api/admin/cancellation-rules/:rule_id", "PUT"): "sp_rule_update",
    ("api/admin/cancellation-rules/:rule_id", "DELETE"): "sp_rule_delete",
    ("api/super-admin/admins", "POST"): "sp_super_admin_create",
    ("api/super-admin/admins/:user_id", "PUT"): "sp_super_admin_update",
    ("api/super-admin/admins/:user_id", "DELETE"): "sp_super_admin_delete",
    ("api/super-admin/admins/:user_id/status", "PATCH"): "sp_super_admin_status",
    ("api/super-admin/users/:user_id/wallet-adjustments", "POST"): "sp_super_user_wallet_adjust",
    ("api/super-admin/floors", "POST"): "sp_floor_create",
    ("api/super-admin/floors/:floor_id", "PUT"): "sp_floor_update",
    ("api/super-admin/floors/:floor_id", "DELETE"): "sp_floor_delete",
    ("api/super-admin/floors/:floor_id/slots", "POST"): "sp_slot_create",
    ("api/super-admin/slots/:slot_id", "PUT"): "sp_slot_update",
    ("api/super-admin/slots/:slot_id", "DELETE"): "sp_slot_delete",
    ("api/super-admin/bookings/:ref/cancel", "POST"): "sp_super_booking_cancel",
    ("api/system/super-admin/session", "PATCH"): "sp_session_timeout_update",
    ("api/system/super-admin/system/status", "PATCH"): "sp_system_status_update",
    ("api/auth/me", "PATCH"): "sp_profile_update",
    ("api/auth/login", "POST"): "sp_login",
}

RESERVED_BINDS = {
    "actor_user_id": "v_actor_id",
    "actor_role": "v_actor_role",
    "body": "v_payload",
    "body_text": "v_payload",
    "internal_token": "v_token",
}


def binds_for(path):
    """Only route params are non-reserved binds. Derive from the path, never
    from the body: a comment such as `-- isn't` defeats literal stripping."""
    return sorted(set(re.findall(r":([A-Za-z_][A-Za-z0-9_]*)", path)))


def rewrite(body, binds):
    # Declarations needed by the copied block.
    decls = ["v_actor_id   NUMBER := p_actor_id;",
             "v_payload    CLOB := p_payload;",
             "v_token      VARCHAR2(4000) := p_token;"]
    for b in binds:
        if b in RESERVED_BINDS:
            continue
        decls.append("v_%-16s VARCHAR2(4000) := JSON_VALUE(p_path, '$.%s');" % (b, b))
    repl = dict(RESERVED_BINDS)
    for b in binds:
        repl.setdefault(b, "v_" + b)
    for old, new in sorted(repl.items(), key=lambda kv: -len(kv[0])):
        body = re.sub(r":" + re.escape(old) + r"\b", new, body)
    body = body.replace("qspark_json(", "j(").replace("qspark_err(", "err(")
    # ORDS handlers use RETURN to exit the anonymous block. Here it would exit
    # the procedure before p_json is assigned; GOTO the finaliser instead.
    body = re.sub(r"(?m)^\s*RETURN;\s*$", "GOTO done;", body)
    body = re.sub(r";\s*RETURN;", "; GOTO done;", body)
    return "\n".join(decls), body


def make_proc(name, path, verb, body):
    binds = binds_for(path)
    decls, body = rewrite(body, binds)
    return f"""
  -- {verb} {path}
  PROCEDURE {name} (
    p_dummy    IN  NUMBER DEFAULT 0,
    p_actor_id IN  NUMBER,
    p_path     IN  CLOB,
    p_payload  IN  CLOB,
    p_token    IN  VARCHAR2 DEFAULT NULL,
    p_json     OUT CLOB
  ) IS
{decls}
  BEGIN
    g_json := NULL;
    BEGIN
{body}
    EXCEPTION
      WHEN OTHERS THEN
        ROLLBACK;
        err(500, SQLERRM);
    END;
    <<done>>
    -- ORDS commits after the handler; the ATP adapter does not. Mirror it.
    COMMIT;
    p_json := g_json;
  END {name};
"""


def main():
    src = SRC.read_text(encoding="utf-8")
    auth = AUTH.read_text(encoding="utf-8")
    handlers = re.findall(r"qspark_h\('([^']+)',\s*'([^']+)',\s*q'!(.*?)!'\);", src, re.S)
    login = re.search(r"p_pattern\s*=>\s*'api/auth/login'.*?p_source\s*=>\s*q'!(.*?)!'\);", auth, re.S)
    if login:
        handlers.append(("api/auth/login", "POST", login.group(1)))

    procs, spec = [], []
    for path, verb, body in handlers:
        key = (path, verb)
        if key not in PROC_NAMES:
            raise SystemExit("UNMAPPED HANDLER: " + repr(key))
        name = PROC_NAMES[key]
        procs.append(make_proc(name, path, verb, body))
        spec.append(f"  PROCEDURE {name} (p_dummy IN NUMBER DEFAULT 0, p_actor_id IN NUMBER, "
                    f"p_path IN CLOB, p_payload IN CLOB, p_token IN VARCHAR2 DEFAULT NULL, "
                    f"p_json OUT CLOB);")

    header = """-- oracle/10_oic_write_wrappers.sql
-- GENERATED by tools/gen_oic_wrappers.py — do not hand-edit.
-- Source: oracle/08c_ords_writes.sql (30 writes) + oracle/08d_ords_auth.sql (login).
-- Contract for OIC ATP adapter: p_json OUT CLOB. No SQL or business rules in OIC.
"""
    body = header + """
SET DEFINE OFF
SET SERVEROUTPUT ON

CREATE OR REPLACE PACKAGE qspark_oic_write AS
""" + "\n".join(spec) + """
END qspark_oic_write;
/

CREATE OR REPLACE PACKAGE BODY qspark_oic_write AS
  g_json CLOB;

  PROCEDURE j(p_data CLOB) IS
  BEGIN
    g_json := p_data;
  END j;

  PROCEDURE err(p_code NUMBER, p_msg VARCHAR2) IS
  BEGIN
    SELECT JSON_OBJECT('code' VALUE p_code, 'error' VALUE p_msg RETURNING CLOB)
      INTO g_json FROM dual;
  END err;
""" + "".join(procs) + """END qspark_oic_write;
/
"""
    OUT.write_text(body, encoding="utf-8")
    print(f"generated {len(handlers)} wrappers -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
