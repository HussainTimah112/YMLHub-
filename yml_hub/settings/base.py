import os
from pathlib import Path

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Environment variables configuration
env = environ.Env(
    # set casting, default value
    DEBUG=(bool, False)
)
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.1/howto/deployment/checklist/

SECRET_KEY = env("SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env("DEBUG")

ALLOWED_HOSTS = ["ymlhub.pythonanywhere.com", "127.0.0.1"]


# Application definition

INSTALLED_APPS = []
DJANGO_COMMON_APPS = [
    "jazzmin",  # Must be before django.contrib.admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
LOCAL_APPS = [
    "base",
    "users",
    "courses",
    "quizzes",
]
THIRD_PARTY_APPS = ["django_ckeditor_5", "rest_framework"]
INSTALLED_APPS = DJANGO_COMMON_APPS + LOCAL_APPS + THIRD_PARTY_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "yml_hub.middleware.parent_redirect.RedirectParentToDashboardMiddleware",
    "yml_hub.middleware.instructor_approval.InstructorApprovalMiddleware",
    "yml_hub.middleware.current_lang.CurrentLangMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "yml_hub.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "yml_hub.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators
AUTH_USER_MODEL = "users.CustomUser"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},  # ✅ Require at least 8 characters
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATIC_URL = "/static/"
# static file finder
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "static"),
]

MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SITE_URL = "http://127.0.0.1:8000"

CKEDITOR_5_CONFIGS = {
    "default": {
        "toolbar": [
            "heading",
            "|",
            "bold",
            "italic",
            "link",
            "bulletedList",
            "numberedList",
            "|",
            "blockQuote",
        ],
        "height": 400,
        "width": "100%",
    },
}

# Jazzmin Admin Configuration - Easy to use admin interface
JAZZMIN_SETTINGS = {
    # Site branding
    "site_title": "YML-HUB Admin",
    "site_header": "YML-HUB",
    "site_brand": "YML-HUB",
    "site_logo": "images/logo.png",
    "login_logo": "images/logo.png",
    "site_logo_classes": "img-circle",
    "site_icon": "images/logo.png",
    
    # Welcome message
    "welcome_sign": "Welcome to YML-HUB Administration",
    "copyright": "YML-HUB © 2025",
    
    # Search functionality - easy access to important models
    "search_model": ["users.CustomUser", "courses.Course", "base.SupportTicket", "quizzes.Quiz"],
    
    # Top menu - quick access to important sections
    "topmenu_links": [
        {"name": "Home", "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "View Site", "url": "/", "new_window": True},
        {"model": "users.CustomUser"},
        {"app": "courses"},
        {"app": "base"},
        {"app": "quizzes"},
    ],
    
    # User menu - quick links for admins
    "usermenu_links": [
        {"name": "View Site", "url": "/", "new_window": True},
        {"model": "users.CustomUser"}
    ],
    
    # Side menu configuration
    "show_sidebar": True,
    "navigation_expanded": True,  # Auto-expand menu for easier navigation
    "hide_apps": [],
    "hide_models": [],
    
    # Menu ordering - organize by importance
    "order_with_respect_to": [
        "users",
        "courses",
        "base",
        "quizzes",
        "auth",
    ],
    
    # Custom icons for better visual organization
    "icons": {
        # Auth
        "auth": "fas fa-users-cog",
        "auth.user": "fas fa-user",
        "auth.Group": "fas fa-users",
        
        # Users
        "users.CustomUser": "fas fa-user-circle",
        "users.UserProfile": "fas fa-id-card",
        "users.StudentParentLink": "fas fa-link",
        "users.InstructorSignInNotification": "fas fa-bell",
        "users.ParentLinkRequest": "fas fa-user-plus",
        
        # Courses
        "courses.Course": "fas fa-book",
        "courses.Lesson": "fas fa-file-alt",
        "courses.Assignment": "fas fa-tasks",
        "courses.AssignmentSubmission": "fas fa-file-upload",
        "courses.Enrollment": "fas fa-user-graduate",
        "courses.CourseReview": "fas fa-star",
        "courses.CourseCategory": "fas fa-folder",
        "courses.CourseMaterial": "fas fa-file-pdf",
        "courses.CourseVideo": "fas fa-video",
        "courses.Wishlist": "fas fa-heart",
        "courses.CourseBadge": "fas fa-award",
        "courses.StudentBadge": "fas fa-trophy",
        "courses.CourseMessage": "fas fa-envelope",
        "courses.CourseNotification": "fas fa-bell",
        "courses.CourseQuiz": "fas fa-question-circle",
        "courses.PlatformQuiz": "fas fa-question",
        "courses.QuizQuestion": "fas fa-question",
        "courses.QuizOption": "fas fa-list",
        "courses.QuizResponse": "fas fa-check-circle",
        "courses.LessonQuiz": "fas fa-quiz",
        "courses.LessonQuizQuestion": "fas fa-question",
        "courses.LessonQuizOption": "fas fa-list",
        "courses.LessonQuizResponse": "fas fa-check",
        
        # Base/Support
        "base.SupportTicket": "fas fa-ticket-alt",
        "base.SupportTicketAttachment": "fas fa-paperclip",
        
        # Quizzes
        "quizzes.Quiz": "fas fa-question-circle",
        "quizzes.QuizAttempt": "fas fa-clipboard-check",
    },
    "default_icon_parents": "fas fa-chevron-circle-right",
    "default_icon_children": "fas fa-circle",
    
    # Related modal - use modals instead of popups for better UX
    "related_modal_active": True,
    
    # UI Tweaks
    "custom_css": None,
    "custom_js": None,
    "use_google_fonts_cdn": True,
    "show_ui_builder": False,  # Hide UI builder to keep it simple
    
    # Change form format - use horizontal tabs for better organization
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {},
    "language_chooser": False,
}

# Jazzmin UI Tweaks - Clean and professional look
JAZZMIN_UI_TWEAKS = {
    "theme": "default",
    "dark_mode_theme": None,
    "navbar_small_text": False,
    "footer_small_text": True,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": False,
    "accent": "accent-primary",
    "navbar": "navbar-white navbar-light",
    "no_navbar_border": False,
    "navbar_fixed": True,  # Fixed navbar for easier navigation
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,  # Fixed sidebar for easier navigation
    "sidebar": "sidebar-dark-primary",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": True,  # Indent children for better hierarchy
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": False,
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success",
    },
}