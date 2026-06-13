from django.db import models
from django.conf import settings
from django.utils import timezone


class SupportTicket(models.Model):
    """Support ticket model for users to submit issues and get help"""
    
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    TICKET_TYPE_CHOICES = [
        ('technical', 'Technical Issue'),
        ('billing', 'Billing'),
        ('course', 'Course Related'),
        ('account', 'Account Issue'),
        ('other', 'Other'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_tickets',
        help_text="User who submitted the ticket"
    )
    ticket_number = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        help_text="Unique ticket number"
    )
    subject = models.CharField(
        max_length=255,
        help_text="Brief description of the issue"
    )
    description = models.TextField(
        help_text="Detailed description of the problem"
    )
    ticket_type = models.CharField(
        max_length=20,
        choices=TICKET_TYPE_CHOICES,
        default='other',
        help_text="Type of ticket"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='open',
        help_text="Current status of the ticket"
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default='medium',
        help_text="Priority level of the ticket"
    )
    admin_response = models.TextField(
        blank=True,
        null=True,
        help_text="Admin's response to the ticket"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When the ticket was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="Last update time"
    )
    resolved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the ticket was resolved"
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_tickets',
        limit_choices_to={'role': 'admin'},
        help_text="Admin who resolved the ticket"
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Support Ticket"
        verbose_name_plural = "Support Tickets"
    
    def __str__(self):
        return f"#{self.ticket_number} - {self.subject} ({self.user.username})"
    
    def save(self, *args, **kwargs):
        if not self.ticket_number:
            # Generate unique ticket number
            timestamp = timezone.now().strftime('%Y%m%d')
            last_ticket = SupportTicket.objects.filter(
                ticket_number__startswith=timestamp
            ).order_by('-ticket_number').first()
            
            if last_ticket:
                last_num = int(last_ticket.ticket_number[-4:])
                new_num = last_num + 1
            else:
                new_num = 1
            
            self.ticket_number = f"{timestamp}{new_num:04d}"
        
        # Set resolved_at when status changes to resolved
        if self.status == 'resolved' and not self.resolved_at:
            self.resolved_at = timezone.now()
        elif self.status != 'resolved':
            self.resolved_at = None
        
        super().save(*args, **kwargs)


class SupportTicketAttachment(models.Model):
    """Attachments for support tickets"""
    
    ticket = models.ForeignKey(
        SupportTicket,
        on_delete=models.CASCADE,
        related_name='attachments',
        help_text="Ticket this attachment belongs to"
    )
    file = models.FileField(
        upload_to='support_tickets/%Y/%m/%d/',
        help_text="Attached file (image, document, etc.)"
    )
    file_name = models.CharField(
        max_length=255,
        help_text="Original file name"
    )
    file_size = models.PositiveIntegerField(
        help_text="File size in bytes"
    )
    uploaded_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When the file was uploaded"
    )
    
    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = "Ticket Attachment"
        verbose_name_plural = "Ticket Attachments"
    
    def __str__(self):
        return f"{self.file_name} - {self.ticket.ticket_number}"
    
    def save(self, *args, **kwargs):
        if self.file and not self.file_name:
            self.file_name = self.file.name
        if self.file and not self.file_size:
            self.file_size = self.file.size
        super().save(*args, **kwargs)

