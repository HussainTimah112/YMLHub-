import re
from django import forms
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError

User = get_user_model()


class SignupForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500'}),
        help_text="Password must be at least 8 characters long, contain a capital letter, and a special character."
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500'})
    )
    
    # Override role field to exclude admin option
    role = forms.ChoiceField(
        choices=[choice for choice in User.Role.choices if choice[0] != User.Role.ADMIN],
        initial=User.Role.STUDENT,
        widget=forms.Select(attrs={'class': 'w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500', 'id': 'role-select'})
    )
    
    # CV file upload field (required for instructors)
    cv_file = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={
            'class': 'w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
            'accept': '.pdf,.doc,.docx',
            'id': 'cv_file'
        }),
        help_text="Upload your CV (PDF or Word document). Required for instructors."
    )
    
    # Phone number field (required for instructors)
    phone_number = forms.CharField(
        required=False,
        max_length=15,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
            'placeholder': '05XXXXXXXX',
            'id': 'phone_number'
        }),
        help_text="Phone number must start with 05 and be at least 10 characters. Required for instructors."
    )

    class Meta:
        model = User
        fields = ["role", "username", "email", "password", "cv_file", "phone_number"]

    def clean_username(self):
        username = self.cleaned_data.get("username")

        # Custom username length check
        if username and len(username) < 6:
            raise ValidationError("Username must be at least 6 characters long.")
        return username

    def clean_password(self):
        password = self.cleaned_data.get("password")
        
        if password:
            # Check minimum password length
            if len(password) < 8:
                raise forms.ValidationError("Password must be at least 8 characters long.")
            
            # Check for capital letter
            if not re.search(r'[A-Z]', password):
                raise forms.ValidationError("Password must contain at least one capital letter.")
            
            # Check for special character
            if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
                raise forms.ValidationError("Password must contain at least one special character.")
        
        return password

    def clean_phone_number(self):
        phone_number = self.cleaned_data.get("phone_number")
        role = self.cleaned_data.get("role")
        phone_number = phone_number.strip() if phone_number else ""
        
        # Only validate if instructor
        if role == User.Role.INSTRUCTOR:
            if not phone_number:
                raise forms.ValidationError("Phone number is required for instructors.")
            
            # Check if starts with 05
            if not phone_number.startswith('05'):
                raise forms.ValidationError("Phone number must start with 05.")
            
            # Check minimum length
            if len(phone_number) < 10:
                raise forms.ValidationError("Phone number must be at least 10 characters.")
            
            # Check if all remaining characters are digits
            if not phone_number[2:].isdigit():
                raise forms.ValidationError("Phone number must contain only digits after 05.")
            
            # Check for duplicate phone numbers (case-insensitive, excluding current user)
            existing_user = User.objects.filter(phone_number__iexact=phone_number).exclude(pk=self.instance.pk if self.instance.pk else None).first()
            if existing_user:
                raise forms.ValidationError(
                    "This phone number is already registered to another account."
                )
            
            return phone_number
        
        # Non-instructors: normalize to None to bypass unique constraint checks for blanks
        return phone_number or None

    def clean_cv_file(self):
        role = self.cleaned_data.get("role")
        
        # Only validate if instructor
        if role == User.Role.INSTRUCTOR:
            # Check if file is provided
            uploaded_file = None
            if self.files and "cv_file" in self.files:
                uploaded_file = self.files["cv_file"]
            
            if not uploaded_file:
                raise forms.ValidationError("CV file is required for instructors.")
            
            # Check file extension
            file_name = uploaded_file.name
            file_ext = file_name.split('.')[-1].lower() if '.' in file_name else ''
            if file_ext not in ['pdf', 'doc', 'docx']:
                raise forms.ValidationError("CV must be a PDF or Word document (.pdf, .doc, .docx).")
            
            # Check file size (max 10MB)
            if uploaded_file.size > 10 * 1024 * 1024:
                raise forms.ValidationError("CV file size must not exceed 10MB.")
            
            return uploaded_file
        
        return None

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm = cleaned_data.get("confirm_password")

        # Make sure both passwords match
        if password and confirm and password != confirm:
            raise forms.ValidationError("Passwords do not match.")

        # Run Django's built-in validators (they also check strength)
        if password:
            try:
                password_validation.validate_password(password, user=None)
            except ValidationError as exc:
                raise forms.ValidationError({"password": exc.messages})

        return cleaned_data


class LoginForm(forms.Form):
    username = forms.CharField()
    password = forms.CharField(widget=forms.PasswordInput)

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get("username")
        password = cleaned_data.get("password")
        user = authenticate(username=username, password=password)

        if not user:
            raise forms.ValidationError("Invalid username or password.")

        return cleaned_data


class ParentLinkRequestForm(forms.Form):
    """
    Form for parents to request linking with student account.
    
    ONE-WAY ONLY: This form is exclusively for parents to send requests to students.
    Students cannot use this form to request links to parents.
    """
    student_username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
            'placeholder': 'Enter student username'
        }),
        help_text="Enter the username of your child's student account"
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
            'rows': 3,
            'placeholder': 'Optional message to your child...'
        }),
        help_text="Optional message to send with the link request"
    )
    
    def clean_student_username(self):
        username = self.cleaned_data.get('student_username')
        if not username:
            raise forms.ValidationError("Please enter a student username.")
        
        try:
            student = User.objects.get(username=username, role=User.Role.STUDENT)
        except User.DoesNotExist:
            raise forms.ValidationError(f"No student account found with username '{username}'.")
        
        return username


class InstructorSignInNotificationAdminForm(forms.ModelForm):
    """Custom form for InstructorSignInNotification admin to include can_create_courses field"""
    can_create_courses = forms.BooleanField(
        required=False,
        help_text="Allow this instructor to create courses. Only admins can grant this permission.",
        label="Can create course"
    )
    
    class Meta:
        from .models import InstructorSignInNotification
        model = InstructorSignInNotification
        fields = '__all__'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.instructor:
            # Set initial value from the instructor's can_create_courses field
            self.fields['can_create_courses'].initial = self.instance.instructor.can_create_courses