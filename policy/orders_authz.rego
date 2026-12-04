package orders_authz

import rego.v1

default allow := false
p := object.get(input, "principal", null)
req := object.get(input, "request", {})

known if {
    is_object(p)
    object.get(p, "principal_id", null) == object.get(req, "principal_id", null)
}

valid_region if {
    trusted := object.get(p, "region", null)
    trusted != null
    trusted != ""
    trusted == object.get(req, "region", null)
}

reason := "UNKNOWN_PRINCIPAL" if {
    not known
} else := "ROLE_DENIED" if {
    object.get(p, "role", null) != "agent"
} else := "ACTION_DENIED" if {
    object.get(req, "action", null) != "read"
} else := "RESOURCE_DENIED" if {
    object.get(req, "resource", null) != "orders_agent"
} else := "REGION_DENIED" if {
    not valid_region
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

region := p.region if allow
