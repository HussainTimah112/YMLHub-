from django import forms
from django.core.exceptions import ValidationError
from .models import Course

class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            "title", "description", "language",
            "status", "thumbnail", "level", "learning_points", "learning_points_count",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "w-full border rounded-lg px-3 py-2"}),
            "description": forms.Textarea(attrs={"rows": 6, "class": "w-full border rounded-lg px-3 py-2"}),
            "language": forms.Select(attrs={"class": "w-full border rounded-lg px-3 py-2"}),
            "status": forms.Select(attrs={"class": "w-full border rounded-lg px-3 py-2"}),
            "level": forms.Select(attrs={"class": "w-full border rounded-lg px-3 py-2"}),
            "learning_points": forms.Textarea(attrs={"rows": 3, "class": "w-full border rounded-lg px-3 py-2"}),
            "learning_points_count": forms.NumberInput(attrs={"class": "w-full border rounded-lg px-3 py-2", "min": 10, "max": 100}),
        }
    
    def clean_title(self):
        title = self.cleaned_data.get('title')
        if title:
            # Check for duplicate course titles (case-insensitive)
            queryset = Course.objects.filter(title__iexact=title)
            
            # If editing an existing course, exclude it from the check
            if self.instance and self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise ValidationError(
                    "A course with this name already exists. Please choose a different name."
                )
        return title
