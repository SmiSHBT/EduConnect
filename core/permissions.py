from rest_framework import permissions


class IsAdminRole(permissions.BasePermission):
    """
    Permission that checks if user has role='admin' instead of is_staff.
    This allows access based on the custom 'role' field in the User model.
    """
    def has_permission(self, request, view):
        return bool(
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'admin'
        )


class IsAdmin(permissions.BasePermission):
    """
    Permission that treats a user as admin if they are staff, superuser,
    or have the custom `role == 'admin'` flag. Use this where code expects
    Django's `IsAdminUser` but you also want to support the custom role field.
    """
    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        return bool(
            user and
            getattr(user, 'is_authenticated', False) and (
                getattr(user, 'is_staff', False) or
                getattr(user, 'is_superuser', False) or
                getattr(user, 'role', None) == 'admin'
            )
        )
