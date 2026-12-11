from rest_framework.permissions import BasePermission


class IsAdminOrSuperAdmin(BasePermission):
    """Gate for admin-console endpoints. Role-based restriction is
    temporarily disabled (explicit request) -- any staff account passes,
    not just admin/superadmin, until the admin console is far enough along
    to reinstate per-role access (house standard §4 role booleans, not
    Django Groups). Restore the `and (user.is_admin or user.is_superadmin)`
    clause below when that's ready."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff)
