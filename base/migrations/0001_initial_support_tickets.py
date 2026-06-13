# Generated manually for Support Ticket system
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='SupportTicket',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ticket_number', models.CharField(editable=False, help_text='Unique ticket number', max_length=20, unique=True)),
                ('subject', models.CharField(help_text='Brief description of the issue', max_length=255)),
                ('description', models.TextField(help_text='Detailed description of the problem')),
                ('ticket_type', models.CharField(choices=[('technical', 'Technical Issue'), ('billing', 'Billing'), ('course', 'Course Related'), ('account', 'Account Issue'), ('other', 'Other')], default='other', help_text='Type of ticket', max_length=20)),
                ('status', models.CharField(choices=[('open', 'Open'), ('in_progress', 'In Progress'), ('resolved', 'Resolved'), ('closed', 'Closed')], default='open', help_text='Current status of the ticket', max_length=20)),
                ('priority', models.CharField(choices=[('low', 'Low'), ('medium', 'Medium'), ('high', 'High'), ('urgent', 'Urgent')], default='medium', help_text='Priority level of the ticket', max_length=20)),
                ('admin_response', models.TextField(blank=True, help_text="Admin's response to the ticket", null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True, help_text='When the ticket was created')),
                ('updated_at', models.DateTimeField(auto_now=True, help_text='Last update time')),
                ('resolved_at', models.DateTimeField(blank=True, help_text='When the ticket was resolved', null=True)),
                ('resolved_by', models.ForeignKey(blank=True, help_text='Admin who resolved the ticket', limit_choices_to={'role': 'admin'}, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='resolved_tickets', to=settings.AUTH_USER_MODEL)),
                ('user', models.ForeignKey(help_text='User who submitted the ticket', on_delete=django.db.models.deletion.CASCADE, related_name='support_tickets', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Support Ticket',
                'verbose_name_plural': 'Support Tickets',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='SupportTicketAttachment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('file', models.FileField(help_text='Attached file (image, document, etc.)', upload_to='support_tickets/%Y/%m/%d/')),
                ('file_name', models.CharField(help_text='Original file name', max_length=255)),
                ('file_size', models.PositiveIntegerField(help_text='File size in bytes')),
                ('uploaded_at', models.DateTimeField(auto_now_add=True, help_text='When the file was uploaded')),
                ('ticket', models.ForeignKey(help_text='Ticket this attachment belongs to', on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='base.supportticket')),
            ],
            options={
                'verbose_name': 'Ticket Attachment',
                'verbose_name_plural': 'Ticket Attachments',
                'ordering': ['-uploaded_at'],
            },
        ),
    ]

