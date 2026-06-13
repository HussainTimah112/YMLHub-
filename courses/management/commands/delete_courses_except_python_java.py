"""
Management command to delete all courses except Python and Java courses.
Run with: python manage.py delete_courses_except_python_java
"""
from django.core.management.base import BaseCommand
from courses.models import Course


class Command(BaseCommand):
    help = 'Deletes all courses except those with "Python" or "Java" in the title'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be deleted without actually deleting',
        )
        parser.add_argument(
            '--yes',
            action='store_true',
            help='Skip confirmation and delete immediately',
        )

    def handle(self, *args, **options):
        # Get all courses
        all_courses = Course.objects.all()
        
        # Find courses to keep - the specific courses created by the management command
        # "Python Programming" and "JavaScript Programming"
        courses_to_keep = Course.objects.filter(
            title__iexact='Python Programming'
        ) | Course.objects.filter(
            title__iexact='JavaScript Programming'
        )
        
        # Get IDs of courses to keep
        keep_ids = set(courses_to_keep.values_list('id', flat=True))
        
        # Find courses to delete
        courses_to_delete = Course.objects.exclude(id__in=keep_ids)
        
        # Display what will be kept
        self.stdout.write(self.style.SUCCESS('\n=== Courses to KEEP ==='))
        if courses_to_keep.exists():
            for course in courses_to_keep:
                self.stdout.write(f'  ✓ {course.title} (ID: {course.id})')
        else:
            self.stdout.write(self.style.WARNING('  No Python or Java courses found!'))
        
        # Display what will be deleted
        self.stdout.write(self.style.WARNING('\n=== Courses to DELETE ==='))
        if courses_to_delete.exists():
            for course in courses_to_delete:
                self.stdout.write(f'  ✗ {course.title} (ID: {course.id}) - {course.status}')
        else:
            self.stdout.write(self.style.SUCCESS('  No courses to delete!'))
        
        # Summary
        self.stdout.write(f'\n📊 Summary:')
        self.stdout.write(f'   Total courses: {all_courses.count()}')
        self.stdout.write(f'   Courses to keep: {courses_to_keep.count()}')
        self.stdout.write(f'   Courses to delete: {courses_to_delete.count()}')
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('\n⚠️  DRY RUN MODE - No courses were actually deleted'))
            self.stdout.write(self.style.WARNING('   Run without --dry-run to perform the deletion'))
            return
        
        # Confirm deletion
        if courses_to_delete.exists():
            if not options['yes']:
                self.stdout.write(self.style.ERROR('\n⚠️  WARNING: This will permanently delete the courses listed above!'))
                confirm = input('Type "DELETE" to confirm: ')
                
                if confirm != 'DELETE':
                    self.stdout.write(self.style.ERROR('Deletion cancelled.'))
                    return
            
            # Delete courses
            deleted_count = 0
            for course in courses_to_delete:
                course_title = course.title
                course.delete()
                deleted_count += 1
                self.stdout.write(self.style.SUCCESS(f'  ✓ Deleted: {course_title}'))
            
            self.stdout.write(self.style.SUCCESS(f'\n✅ Successfully deleted {deleted_count} course(s)'))
            self.stdout.write(self.style.SUCCESS(f'✅ Kept {courses_to_keep.count()} course(s)'))
        else:
            self.stdout.write(self.style.SUCCESS('\n✅ No courses to delete!'))

