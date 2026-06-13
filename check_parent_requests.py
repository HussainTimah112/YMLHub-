"""
Quick script to check ParentLinkRequest data in the database
Run this to verify requests exist and are queryable

Usage:
    python manage.py shell < check_parent_requests.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'yml_hub.settings')
django.setup()

from users.models import ParentLinkRequest, CustomUser

print("\n" + "="*70)
print("PARENT LINK REQUESTS - DATABASE CHECK")
print("="*70)

# Get all requests
all_requests = ParentLinkRequest.objects.all().select_related('parent', 'student')

print(f"\n📊 Total ParentLinkRequests in database: {all_requests.count()}")

if all_requests.count() == 0:
    print("\n⚠️  No requests found in database!")
    print("   → If you just sent a request, it may not have been created.")
    print("   → Check Django logs for errors during request creation.")
else:
    print("\n✅ Requests found:")
    for req in all_requests:
        print(f"\n   ID: {req.id}")
        print(f"   Parent: {req.parent.username} (ID: {req.parent.id}, Role: {req.parent.role})")
        print(f"   Student: {req.student.username} (ID: {req.student.id}, Role: {req.student.role})")
        print(f"   Status: {req.status}")
        print(f"   Requested: {req.requested_at}")
        if req.responded_at:
            print(f"   Responded: {req.responded_at}")
        if req.message:
            print(f"   Message: {req.message[:50]}...")

# Check pending requests
pending_requests = ParentLinkRequest.objects.filter(status='pending')
print(f"\n📋 Pending requests: {pending_requests.count()}")

if pending_requests.count() > 0:
    print("\n✅ Pending requests:")
    for req in pending_requests.select_related('parent', 'student'):
        print(f"   • Parent: {req.parent.username} → Student: {req.student.username}")
        
        # Test if queryable by student
        student_query = ParentLinkRequest.objects.filter(
            student=req.student,
            status='pending'
        )
        student_id_query = ParentLinkRequest.objects.filter(
            student_id=req.student.id,
            status='pending'
        )
        
        print(f"     ✓ Queryable by student object: {student_query.exists()}")
        print(f"     ✓ Queryable by student_id: {student_id_query.exists()}")

# Get all students
print("\n" + "="*70)
print("STUDENTS WITH PENDING REQUESTS")
print("="*70)

students_with_requests = CustomUser.objects.filter(
    role=CustomUser.Role.STUDENT,
    parent_link_requests_received__status='pending'
).distinct()

print(f"\n👥 Students with pending requests: {students_with_requests.count()}")

for student in students_with_requests:
    requests_for_student = ParentLinkRequest.objects.filter(
        student=student,
        status='pending'
    )
    print(f"\n   Student: {student.username} (ID: {student.id})")
    print(f"   Pending requests: {requests_for_student.count()}")
    for req in requests_for_student:
        print(f"     → From: {req.parent.username} (ID: {req.parent.id})")

print("\n" + "="*70)
print("VERIFICATION COMPLETE")
print("="*70 + "\n")

