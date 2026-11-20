# Revised OIC object map — CTO plan

Status: planned; live objects are the two connections only. Updated 2026-11-20.

## Project

| Name | Identifier | Contents |
|---|---|---|
| `QSPARK_V3` | `QSPARK_V3` | All OIC connections and all write integrations. |

## Connections — final count: 2

| Name | Role | Adapter | Usage | Status |
|---|---|---|---|---|
| `QSPARK DATABASE` | Invoke | Oracle ATP (wallet + password) | All write stored-procedure calls | Configured; move into project |
| `QSPARK WRITE TRIGGER` | Trigger | REST | REST trigger for all 6 write integrations | Repurpose existing `QSPARK GET TRIGGER` or create if rename fails |

No ORDS invoke connection and no separate GET trigger are needed.

## Integrations — final count: 6

GETs are excluded because they remain on ORDS.

### 1. `QSPARK_AUTH_V1` — 2 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `login` | POST `/auth/login` | `sp_login` |
| `profile_update` | PATCH `/auth/me` | `sp_profile_update` |

### 2. `QSPARK_BOOKING_WRITES_V1` — 5 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `booking_hold` | POST `/bookings/hold` | `sp_booking_hold` |
| `booking_confirm` | POST `/bookings/{ref}/confirm` | `sp_booking_confirm` |
| `booking_cancel` | POST `/bookings/{ref}/cancel` | `sp_booking_cancel` |
| `booking_qr_generate` | POST `/qr/generate` | `sp_booking_qr_generate` |
| `booking_qr_scan` | POST `/qr/scan` | `sp_booking_qr_scan` |

`/api/admin/qr/scan` maps to `booking_qr_scan`.

### 3. `QSPARK_ADMIN_USERS_V1` — 4 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `admin_user_create` | POST `/admin/users` | `sp_admin_user_create` |
| `admin_user_update` | PUT `/admin/users/{id}` | `sp_admin_user_update` |
| `admin_user_delete` | DELETE `/admin/users/{id}` | `sp_admin_user_delete` |
| `admin_user_wallet_adjust` | POST `/admin/users/{id}/wallet-adjustments` | `sp_admin_user_wallet_adjust` |

### 4. `QSPARK_ADMIN_CONFIG_V1` — 4 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `admin_slot_control` | PATCH `/admin/slots/{id}/control-status` | `sp_admin_slot_control` |
| `rule_create` | POST `/admin/cancellation-rules` | `sp_rule_create` |
| `rule_update` | PUT `/admin/cancellation-rules/{id}` | `sp_rule_update` |
| `rule_delete` | DELETE `/admin/cancellation-rules/{id}` | `sp_rule_delete` |

`/api/admin/master/slots/{id}/status` maps to `admin_slot_control`.

### 5. `QSPARK_SUPER_ADMIN_ADMINS_V1` — 4 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `super_admin_create` | POST `/super-admin/admins` | `sp_super_admin_create` |
| `super_admin_update` | PUT `/super-admin/admins/{id}` | `sp_super_admin_update` |
| `super_admin_delete` | DELETE `/super-admin/admins/{id}` | `sp_super_admin_delete` |
| `super_admin_status` | PATCH `/super-admin/admins/{id}/status` | `sp_super_admin_status` |

### 6. `QSPARK_SUPER_ADMIN_INFRA_V1` — 10 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `super_user_wallet_adjust` | POST `/super-admin/users/{id}/wallet-adjustments` | `sp_super_user_wallet_adjust` |
| `floor_create` | POST `/super-admin/floors` | `sp_floor_create` |
| `floor_update` | PUT `/super-admin/floors/{id}` | `sp_floor_update` |
| `floor_delete` | DELETE `/super-admin/floors/{id}` | `sp_floor_delete` |
| `slot_create` | POST `/super-admin/floors/{id}/slots` | `sp_slot_create` |
| `slot_update` | PUT `/super-admin/slots/{id}` | `sp_slot_update` |
| `slot_delete` | DELETE `/super-admin/slots/{id}` | `sp_slot_delete` |
| `super_booking_cancel` | POST `/super-admin/bookings/{ref}/cancel` | `sp_super_booking_cancel` |
| `system_status_update` | PATCH `/system/super-admin/system/status` | `sp_system_status_update` |
| `page_access_patch` | PATCH `/system/page-access` | `sp_page_access_patch` |

## Totals

| Item | Count |
|---|---:|
| Projects | 1 |
| Connections | 2 |
| Integrations | 6 |
| REST operations | 29 |
| Wrapper procedures | 29 |
| OIC GET integrations | 0 |
| ORDS read handlers kept | 57 templates / 70 handlers |
