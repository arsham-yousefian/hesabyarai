ROLE_PERMISSIONS = {
 "owner": {"*"},
 "admin": {"company:read", "company:update", "members:read", "members:manage", "accounting:read", "accounting:write", "reports:read", "settings:manage"},
 "accountant": {"company:read", "accounting:read", "accounting:write", "reports:read"},
 "viewer": {"company:read", "accounting:read", "reports:read"},
}

def has_permission(role: str | None, permission: str) -> bool:
    grants = ROLE_PERMISSIONS.get(role or "", set())
    return "*" in grants or permission in grants
