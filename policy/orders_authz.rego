package orders_authz

import rego.v1

# Từ chối mặc định. Principal đến từ registry tin cậy, region chỉ lấy từ principal.
default allow := false

trusted_principal if {
    is_object(input.principal)
    input.principal.principal_id == input.request.principal_id
}

region_granted if {
    is_string(input.principal.region)
    input.principal.region != ""
    input.principal.region == input.request.region
}

# Mã lý do theo thứ tự ưu tiên trong docs/POLICY.md.
reason := "UNKNOWN_PRINCIPAL" if not trusted_principal
else := "ROLE_DENIED" if not input.principal.role == "agent"
else := "ACTION_DENIED" if not input.request.action == "read"
else := "RESOURCE_DENIED" if not input.request.resource == "orders_agent"
else := "REGION_DENIED" if not region_granted
else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

# Chỉ lộ vùng của principal khi được phép.
region := input.principal.region if allow
