"""Permission model and filter helpers.

Permissions are evaluated server-side, *before* data is handed to any
caller. Never retrieve first and filter later in your LLM/agent layer.
"""

from owce.permissions.policy import Identity, PermissionPolicy

__all__ = ["Identity", "PermissionPolicy"]
