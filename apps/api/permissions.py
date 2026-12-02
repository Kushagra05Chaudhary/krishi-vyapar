from rest_framework.permissions import BasePermission

from apps.accounts import roles


class IsActiveAppUser(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and getattr(u, "is_authenticated", False) and u.get("account_status") == "active")


class HasRole(BasePermission):
    def has_permission(self, request, view):
        allowed = getattr(view, "allowed_roles", None)
        if not allowed:
            return True
        return bool(request.user and request.user.get("role") in allowed)


class HasPerm(BasePermission):
    def has_permission(self, request, view):
        perm = getattr(view, "required_perm", None)
        if not perm:
            return True
        return roles.has_perm(request.user, perm)
