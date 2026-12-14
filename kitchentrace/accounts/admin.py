from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from kitchentrace.accounts.models import User

# The role decides each access, so the site shows no group.
admin.site.unregister(Group)
admin.site.site_header = "Quản trị KitchenTrace"
admin.site.site_title = "Quản trị KitchenTrace"
admin.site.index_title = "Bảng điều khiển"


@admin.register(User)
class RoleUserAdmin(UserAdmin):
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Thông tin cá nhân", {"fields": ("first_name", "last_name", "email")}),
        ("Vai trò", {"fields": ("role", "is_active", "is_staff", "is_superuser")}),
        ("Mốc thời gian", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (*UserAdmin.add_fieldsets, ("Vai trò", {"fields": ("role",)}))
    readonly_fields = ("is_staff", "is_superuser", "last_login", "date_joined")
    list_display = ("username", "role", "is_active", "last_login")
    list_filter = ("role", "is_active")
    filter_horizontal = ()
