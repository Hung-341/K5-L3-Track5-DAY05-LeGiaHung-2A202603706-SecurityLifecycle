package orders_authz

import rego.v1

default allow := false

# Principal lấy từ registry; thiếu hoặc không khớp danh tính trong request thì coi như không biết.
known if {
    is_object(input.principal)
    input.principal.principal_id == input.request.principal_id
}

# Vùng được cấp nằm ở principal. Request chỉ được khai đúng vùng đó.
region_ok if {
    is_string(input.principal.region)
    input.principal.region != ""
    input.request.region == input.principal.region
}

# Dùng "not x == y" thay cho "x != y" để trường bị thiếu cũng rơi vào nhánh từ chối.
reason := "UNKNOWN_PRINCIPAL" if {
    not known
} else := "ROLE_DENIED" if {
    not input.principal.role == "agent"
} else := "ACTION_DENIED" if {
    not input.request.action == "read"
} else := "RESOURCE_DENIED" if {
    not input.request.resource == "orders_agent"
} else := "REGION_DENIED" if {
    not region_ok
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

region := input.principal.region if allow
