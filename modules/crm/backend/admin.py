from django.contrib import admin

from .models import Activity, Contact, Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ["display_id", "name", "city", "kind", "updated_at"]
    search_fields = ["name", "city", "display_id"]
    readonly_fields = ["display_id", "number", "user", "created_at", "updated_at"]


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ["display_id", "last_name", "first_name", "organization", "role"]
    search_fields = ["last_name", "first_name", "email", "display_id"]
    readonly_fields = ["display_id", "user", "created_at", "updated_at"]


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ["display_id", "kind", "organization", "summary", "occurred_at", "user"]
    list_filter = ["kind"]
    readonly_fields = ["display_id", "created_at", "updated_at"]
