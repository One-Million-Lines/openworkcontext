# Permissions

OWCE has a small, deliberately boring permission model. Every read goes
through a `PermissionPolicy`; nothing reaches the caller without first
being filtered.

## Identity

```python
from owce.permissions.policy import Identity

me = Identity(
    user_id="alice",
    tenant_id="acme",
    groups=["finance", "leadership"],
    is_superuser=False,
)
```

Pass an `Identity` to every read-side service.

## Visibility levels

Each record carries a `Permission`:

| Visibility | Who sees it                                 |
| ---------- | ------------------------------------------- |
| `private`  | Only the owner (and members of allowed groups) |
| `tenant`   | Anyone in the same `tenant_id`              |
| `public`   | Everyone                                    |

The default `PermissionPolicy.can_read()` checks (in order):
1. **Public** records are visible to everyone.
2. Superusers see everything.
3. Tenant must match.
4. `private` records require ownership or group overlap.

## Custom policy

```python
from owce.permissions.policy import PermissionPolicy

class DenyExternal(PermissionPolicy):
    def can_read(self, identity, record):
        if record.metadata.get("classification") == "internal-only" \
           and "employees" not in identity.groups:
            return False
        return super().can_read(identity, record)

engine.permissions = DenyExternal()
```

Every search / entity / timeline / memory call now goes through your
override. There is no other knob to tune.
