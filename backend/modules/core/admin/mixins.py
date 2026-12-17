class RoleAdminMixin:
    """Доступ в админку по ролям: суперпользователь или staff с нужной ролью."""
    allowed_roles = ()

    def _has_role_access(self, request):
        user = request.user
        if not (user.is_active and user.is_staff):
            return False
        if user.is_superuser:
            return True
        return user.roles.filter(role__name__in=self.allowed_roles).exists()

    def has_module_permission(self, request):
        return self._has_role_access(request)

    def has_view_permission(self, request, obj=None):
        return self._has_role_access(request)

    def has_change_permission(self, request, obj=None):
        return self._has_role_access(request)

    def has_add_permission(self, request):
        return self._has_role_access(request)

    def has_delete_permission(self, request, obj=None):
        return self._has_role_access(request)
