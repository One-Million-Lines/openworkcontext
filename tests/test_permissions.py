from owce.models import Permission, WorkObject
from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.memory import MemoryStorage


def setup_store():
    s = MemoryStorage()
    s.initialize()
    return s


def test_no_permissions_means_tenant_visible():
    s = setup_store()
    p = PermissionPolicy(s)
    assert p.can_read(Identity("u", "t"), [])


def test_private_allowed_user():
    s = setup_store()
    perm = Permission(tenant_id="t", visibility="private", allowed_users=["alice"])
    s.upsert("permission", perm)
    p = PermissionPolicy(s)
    assert p.can_read(Identity("alice", "t"), [perm.id])
    assert not p.can_read(Identity("bob", "t"), [perm.id])


def test_group_allowed():
    s = setup_store()
    perm = Permission(tenant_id="t", visibility="private", allowed_groups=["eng"])
    s.upsert("permission", perm)
    p = PermissionPolicy(s)
    assert p.can_read(Identity("u", "t", groups=["eng"]), [perm.id])


def test_public_visibility():
    s = setup_store()
    perm = Permission(tenant_id="t", visibility="public")
    s.upsert("permission", perm)
    p = PermissionPolicy(s)
    assert p.can_read(Identity("anyone", "other"), [perm.id])


def test_superuser_bypasses():
    s = setup_store()
    p = PermissionPolicy(s)
    assert p.can_read(Identity("root", "t", is_superuser=True), ["nope"])


def test_filter_records_drops_other_tenants():
    s = setup_store()
    p = PermissionPolicy(s)
    recs = [WorkObject(tenant_id="t"), WorkObject(tenant_id="other")]
    out = p.filter_records(Identity("u", "t"), recs)
    assert len(out) == 1 and out[0].tenant_id == "t"
