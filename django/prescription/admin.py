from django.contrib import admin
from .models import (
    Store, User, ChatMessage, ChatThread,
    Prescription, PrescriptionResponse,
    PrescriptionResponseMedicine, PrescriptionTargetStore,
    WSEventLog, Rating, PrescriptionResponseStatusHistory
)
from rest_framework.authtoken.models import Token

# --- Basic Registrations ---
admin.site.register(Rating)
admin.site.register(Store)
admin.site.register(User)
admin.site.register(Prescription)
admin.site.register(Token)
admin.site.register(PrescriptionResponseMedicine)
admin.site.register(PrescriptionTargetStore)
admin.site.register(ChatThread)
admin.site.register(ChatMessage)

# --- Advanced Registrations ---

class StatusHistoryInline(admin.TabularInline):
    model = PrescriptionResponseStatusHistory
    extra = 0
    readonly_fields = ('from_status', 'to_status', 'reason', 'changed_by_name', 'created_at')
    can_delete = False
    verbose_name = "FSM Audit History"
    verbose_name_plural = "FSM Audit Histories"

@admin.register(PrescriptionResponse)
class PrescriptionResponseAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'store_name', 'user_status', 'is_locked', 'created_at')
    list_filter = ('user_status', 'is_locked', 'is_unresponsive')
    search_fields = ('id', 'store_name', 'user__name', 'user__mobile')
    readonly_fields = ('created_at', 'updated_at', 'accepted_at', 'processing_at', 'locked_at')
    inlines = [StatusHistoryInline]
    ordering = ('-created_at',)

@admin.register(PrescriptionResponseStatusHistory)
class PrescriptionResponseStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ('response_id', 'from_status', 'to_status', 'changed_by_name', 'created_at')
    list_filter = ('from_status', 'to_status')
    readonly_fields = ('response', 'from_status', 'to_status', 'reason', 'changed_by_name', 'created_at')
    ordering = ('-created_at',)

@admin.register(WSEventLog)
class WSEventLogAdmin(admin.ModelAdmin):
    list_display   = ('event_id_short', 'event_type', 'user_id', 'response_id', 'created_at')
    list_filter    = ('event_type',)
    search_fields  = ('event_id', 'user_id', 'response_id')
    readonly_fields = ('event_id', 'event_type', 'user_id', 'response_id', 'payload', 'created_at')
    ordering       = ('-created_at',)

    def event_id_short(self, obj):
        return obj.event_id[:8] + '…'
    event_id_short.short_description = 'Event ID'
