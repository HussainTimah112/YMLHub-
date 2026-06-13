from django.contrib import admin
from .models import SupportTicket, SupportTicketAttachment


class SupportTicketAttachmentInline(admin.TabularInline):
    """Inline admin for ticket attachments"""
    model = SupportTicketAttachment
    extra = 0
    readonly_fields = ('file_name', 'file_size', 'uploaded_at')
    fields = ('file', 'file_name', 'file_size', 'uploaded_at')
    
    def has_add_permission(self, request, obj=None):
        return False  # Prevent adding attachments from admin


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    """Admin interface for support tickets"""
    list_display = ('ticket_number', 'subject', 'user', 'ticket_type', 'status', 'priority', 'created_at', 'updated_at')
    list_filter = ('status', 'priority', 'ticket_type', 'created_at')
    search_fields = ('ticket_number', 'subject', 'description', 'user__username', 'user__email')
    readonly_fields = ('ticket_number', 'user', 'created_at', 'updated_at', 'resolved_at')
    inlines = [SupportTicketAttachmentInline]
    
    fieldsets = (
        ('Ticket Information', {
            'fields': ('ticket_number', 'user', 'subject', 'description', 'ticket_type', 'status', 'priority')
        }),
        ('Response', {
            'fields': ('admin_response', 'resolved_by', 'resolved_at')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        # Set resolved_by when status changes to resolved
        if obj.status == 'resolved' and not obj.resolved_by:
            obj.resolved_by = request.user
        elif obj.status != 'resolved':
            obj.resolved_by = None
        super().save_model(request, obj, form, change)
    
    actions = ['mark_as_resolved', 'mark_as_closed', 'mark_as_in_progress']
    
    def mark_as_resolved(self, request, queryset):
        """Mark selected tickets as resolved"""
        updated = queryset.update(status='resolved', resolved_by=request.user)
        self.message_user(request, f'{updated} ticket(s) marked as resolved.')
    mark_as_resolved.short_description = "Mark selected tickets as resolved"
    
    def mark_as_closed(self, request, queryset):
        """Mark selected tickets as closed"""
        updated = queryset.update(status='closed')
        self.message_user(request, f'{updated} ticket(s) marked as closed.')
    mark_as_closed.short_description = "Mark selected tickets as closed"
    
    def mark_as_in_progress(self, request, queryset):
        """Mark selected tickets as in progress"""
        updated = queryset.update(status='in_progress')
        self.message_user(request, f'{updated} ticket(s) marked as in progress.')
    mark_as_in_progress.short_description = "Mark selected tickets as in progress"


@admin.register(SupportTicketAttachment)
class SupportTicketAttachmentAdmin(admin.ModelAdmin):
    """Admin interface for ticket attachments"""
    list_display = ('file_name', 'ticket', 'file_size', 'uploaded_at')
    list_filter = ('uploaded_at',)
    search_fields = ('file_name', 'ticket__ticket_number', 'ticket__subject')
    readonly_fields = ('file_name', 'file_size', 'uploaded_at')

