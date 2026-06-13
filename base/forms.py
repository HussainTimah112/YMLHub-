from django import forms
from .models import SupportTicket, SupportTicketAttachment


class SupportTicketForm(forms.ModelForm):
    """Form for submitting support tickets"""
    
    attachments = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={
            'class': 'hidden',
            'id': 'ticket-attachments',
            'accept': 'image/*,.pdf,.doc,.docx,.txt'
        }),
        help_text="Upload files (images, documents) related to your issue"
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make description required
        self.fields['description'].required = True
        self.fields['subject'].required = True
        # Add multiple attribute via JavaScript in template, not in widget attrs
    
    class Meta:
        model = SupportTicket
        fields = ['subject', 'description', 'ticket_type', 'priority']
        widgets = {
            'subject': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500',
                'placeholder': 'Brief description of your issue',
                'data-i18n-placeholder': 'support_create.subject_placeholder'
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500',
                'rows': 6,
                'placeholder': 'Please provide detailed information about your issue...',
                'data-i18n-placeholder': 'support_create.description_placeholder'
            }),
            'ticket_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500'
            }),
            'priority': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500'
            }),
        }
        labels = {
            'subject': 'Subject',
            'description': 'Description',
            'ticket_type': 'Issue Type',
            'priority': 'Priority',
        }
        help_texts = {
            'subject': 'A brief summary of your issue',
            'description': 'Provide as much detail as possible to help us assist you',
            'ticket_type': 'Select the category that best describes your issue',
            'priority': 'How urgent is this issue?',
        }

