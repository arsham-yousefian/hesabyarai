from app.core.permissions import has_permission


def test_role_permission_matrix():
    assert has_permission("owner", "anything:here")
    assert has_permission("admin", "members:manage")
    assert not has_permission("admin", "owner:transfer")
    assert has_permission("accountant", "accounting:write")
    assert not has_permission("accountant", "members:manage")
    assert has_permission("viewer", "reports:read")
    assert not has_permission("viewer", "accounting:write")
    assert not has_permission(None, "reports:read")
