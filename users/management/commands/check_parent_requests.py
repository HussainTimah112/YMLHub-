"""
Django management command to check ParentLinkRequest data
Usage: python manage.py check_parent_requests
"""
from django.core.management.base import BaseCommand
from users.models import ParentLinkRequest, CustomUser


class Command(BaseCommand):
    help = 'Check ParentLinkRequest data in the database'

    def handle(self, *args, **options):
        self.stdout.write("\n" + "="*70)
        self.stdout.write(self.style.SUCCESS("PARENT LINK REQUESTS - DATABASE CHECK"))
        self.stdout.write("="*70)

        # Get all requests
        all_requests = ParentLinkRequest.objects.all().select_related('parent', 'student')
        count = all_requests.count()

        self.stdout.write(f"\nTotal ParentLinkRequests in database: {count}")

        if count == 0:
            self.stdout.write(self.style.WARNING("\nWARNING: No requests found in database!"))
            self.stdout.write("   -> If you just sent a request, it may not have been created.")
            self.stdout.write("   -> Check Django logs for errors during request creation.")
        else:
            self.stdout.write("\nRequests found:")
            for req in all_requests:
                self.stdout.write(f"\n   ID: {req.id}")
                self.stdout.write(f"   Parent: {req.parent.username} (ID: {req.parent.id}, Role: {req.parent.role})")
                self.stdout.write(f"   Student: {req.student.username} (ID: {req.student.id}, Role: {req.student.role})")
                self.stdout.write(f"   Status: {req.status}")
                self.stdout.write(f"   Requested: {req.requested_at}")

                # Test if queryable by student (same query as student_notifications view)
                student_query = ParentLinkRequest.objects.filter(
                    student=req.student,
                    status='pending'
                )
                student_id_query = ParentLinkRequest.objects.filter(
                    student_id=req.student.id,
                    status='pending'
                )

                queryable_by_obj = student_query.exists()
                queryable_by_id = student_id_query.exists()

                if queryable_by_obj and queryable_by_id:
                    self.stdout.write(self.style.SUCCESS(f"     [OK] Queryable by student object: Yes"))
                    self.stdout.write(self.style.SUCCESS(f"     [OK] Queryable by student_id: Yes"))
                else:
                    self.stdout.write(self.style.ERROR(f"     [ERROR] Queryable by student object: {queryable_by_obj}"))
                    self.stdout.write(self.style.ERROR(f"     [ERROR] Queryable by student_id: {queryable_by_id}"))

        # Check pending requests
        pending_requests = ParentLinkRequest.objects.filter(status='pending')
        pending_count = pending_requests.count()
        self.stdout.write(f"\nPending requests: {pending_count}")

        if pending_count > 0:
            self.stdout.write("\nPending requests:")
            for req in pending_requests.select_related('parent', 'student'):
                self.stdout.write(f"   • Parent: {req.parent.username} (ID: {req.parent.id}) → Student: {req.student.username} (ID: {req.student.id})")

        # Get students with pending requests
        self.stdout.write("\n" + "="*70)
        self.stdout.write("STUDENTS WITH PENDING REQUESTS")
        self.stdout.write("="*70)

        students_with_requests = CustomUser.objects.filter(
            role=CustomUser.Role.STUDENT,
            parent_link_requests_received__status='pending'
        ).distinct()

        student_count = students_with_requests.count()
        self.stdout.write(f"\nStudents with pending requests: {student_count}")

        for student in students_with_requests:
            requests_for_student = ParentLinkRequest.objects.filter(
                student=student,
                status='pending'
            )
            self.stdout.write(f"\n   Student: {student.username} (ID: {student.id})")
            self.stdout.write(f"   Pending requests: {requests_for_student.count()}")
            for req in requests_for_student:
                self.stdout.write(f"     → From: {req.parent.username} (ID: {req.parent.id})")

        self.stdout.write("\n" + "="*70)
        self.stdout.write(self.style.SUCCESS("VERIFICATION COMPLETE"))
        self.stdout.write("="*70 + "\n")

