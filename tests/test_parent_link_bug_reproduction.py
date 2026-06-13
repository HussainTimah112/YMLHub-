"""
Test Script: Reproduce Parent Link Request Bug

This script tests the bug where link requests were created but not showing
in student notifications.

Usage:
    python manage.py shell < tests/test_parent_link_bug_reproduction.py
    OR
    python manage.py test users.tests.ParentLinkTest
"""

from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from users.models import ParentLinkRequest, StudentParentLink
from django.db import transaction
import json

User = get_user_model()


class ParentLinkBugReproduction(TestCase):
    """Test script to reproduce and verify fix for parent link bug"""

    def setUp(self):
        """Set up test users"""
        # Create parent user
        self.parent = User.objects.create_user(
            username='testparent',
            email='parent@test.com',
            password='testpass123',
            role=User.Role.PARENT
        )
        
        # Create student user
        self.student = User.objects.create_user(
            username='teststudent',
            email='student@test.com',
            password='testpass123',
            role=User.Role.STUDENT
        )
        
        self.client = Client()

    def test_1_parent_creates_request_via_api(self):
        """Test: Parent creates link request via API"""
        print("\n=== TEST 1: Parent creates request via API ===")
        
        self.client.login(username='testparent', password='testpass123')
        
        response = self.client.post(
            '/accounts/api/parent-link/request/',
            json.dumps({
                'student_username': 'teststudent',
                'message': 'Test message'
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 201)
        data = response.json()
        print(f"✓ Request created: ID={data['request_id']}")
        print(f"  Status: {data['request']['status']}")
        
        return data['request_id']

    def test_2_verify_request_in_database(self):
        """Test: Verify request exists in database"""
        print("\n=== TEST 2: Verify request in database ===")
        
        # Create request
        with transaction.atomic():
            request = ParentLinkRequest.objects.create(
                parent=self.parent,
                student=self.student,
                message='Test message',
                status='pending'
            )
            request_id = request.id
        
        # Verify it exists
        exists = ParentLinkRequest.objects.filter(
            id=request_id,
            status='pending'
        ).exists()
        
        print(f"✓ Request {request_id} exists: {exists}")
        self.assertTrue(exists)
        
        # Verify by student_id query (the bug was here)
        by_student_id = ParentLinkRequest.objects.filter(
            student_id=self.student.id,
            status='pending'
        ).exists()
        print(f"✓ Found by student_id query: {by_student_id}")
        self.assertTrue(by_student_id)
        
        return request_id

    def test_3_student_sees_request_in_api(self):
        """Test: Student can fetch request via API"""
        print("\n=== TEST 3: Student fetches request via API ===")
        
        # Create request
        request = ParentLinkRequest.objects.create(
            parent=self.parent,
            student=self.student,
            message='Test message',
            status='pending'
        )
        
        # Login as student
        self.client.login(username='teststudent', password='testpass123')
        
        # Fetch requests
        response = self.client.get('/accounts/api/parent-link/requests/')
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        print(f"✓ Requests found: {data['count']}")
        print(f"  Request IDs: {[r['id'] for r in data['requests']]}")
        
        # Verify request is in list
        request_ids = [r['id'] for r in data['requests']]
        self.assertIn(request.id, request_ids)
        
        return request.id

    def test_4_student_sees_request_in_view(self):
        """Test: Student sees request in notifications view"""
        print("\n=== TEST 4: Student sees request in view ===")
        
        # Create request
        request = ParentLinkRequest.objects.create(
            parent=self.parent,
            student=self.student,
            message='Test message',
            status='pending'
        )
        
        # Login as student
        self.client.login(username='teststudent', password='testpass123')
        
        # Access notifications page
        response = self.client.get('/notifications/')
        
        self.assertEqual(response.status_code, 200)
        
        # Check context
        context = response.context
        parent_requests = context.get('parent_link_requests', [])
        parent_requests_count = context.get('parent_requests_count', 0)
        
        print(f"✓ Context has {parent_requests_count} requests")
        print(f"  Request IDs in context: {[r.id for r in parent_requests]}")
        
        # Verify request is in context
        request_ids = [r.id for r in parent_requests]
        self.assertIn(request.id, request_ids)
        self.assertGreater(parent_requests_count, 0)

    def test_5_full_flow_parent_to_student(self):
        """Test: Full flow from parent request to student notification"""
        print("\n=== TEST 5: Full flow test ===")
        
        # Step 1: Parent sends request via API
        self.client.login(username='testparent', password='testpass123')
        response = self.client.post(
            '/accounts/api/parent-link/request/',
            json.dumps({
                'student_username': 'teststudent',
                'message': 'Full flow test'
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 201)
        data = response.json()
        request_id = data['request_id']
        print(f"✓ Step 1: Parent created request {request_id}")
        
        # Step 2: Verify in database
        db_request = ParentLinkRequest.objects.filter(
            id=request_id,
            status='pending'
        ).first()
        self.assertIsNotNone(db_request)
        print(f"✓ Step 2: Request verified in database")
        
        # Step 3: Student fetches via API
        self.client.login(username='teststudent', password='testpass123')
        response = self.client.get('/accounts/api/parent-link/requests/')
        
        self.assertEqual(response.status_code, 200)
        api_data = response.json()
        api_request_ids = [r['id'] for r in api_data['requests']]
        self.assertIn(request_id, api_request_ids)
        print(f"✓ Step 3: Student can fetch request via API")
        
        # Step 4: Student views notifications page
        response = self.client.get('/notifications/')
        self.assertEqual(response.status_code, 200)
        
        context = response.context
        view_requests = context.get('parent_link_requests', [])
        view_request_ids = [r.id for r in view_requests]
        self.assertIn(request_id, view_request_ids)
        print(f"✓ Step 4: Student sees request in notifications view")
        
        print("\n=== ALL TESTS PASSED ===")

    def test_6_edge_case_already_linked(self):
        """Test: Edge case - already linked"""
        print("\n=== TEST 6: Edge case - already linked ===")
        
        # Create existing link
        StudentParentLink.objects.create(
            parent=self.parent,
            student=self.student
        )
        
        # Try to create request
        self.client.login(username='testparent', password='testpass123')
        response = self.client.post(
            '/accounts/api/parent-link/request/',
            json.dumps({
                'student_username': 'teststudent',
                'message': 'Should fail'
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertIn('already linked', data['error'].lower())
        print(f"✓ Correctly rejects already linked accounts")

    def test_7_edge_case_invalid_username(self):
        """Test: Edge case - invalid username"""
        print("\n=== TEST 7: Edge case - invalid username ===")
        
        self.client.login(username='testparent', password='testpass123')
        response = self.client.post(
            '/accounts/api/parent-link/request/',
            json.dumps({
                'student_username': 'nonexistent',
                'message': 'Should fail'
            }),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertIn('not found', data['error'].lower())
        print(f"✓ Correctly rejects invalid usernames")


def run_manual_test():
    """
    Manual test script - can be run directly
    
    Usage:
        python manage.py shell
        >>> exec(open('tests/test_parent_link_bug_reproduction.py').read())
        >>> run_manual_test()
    """
    from django.contrib.auth import get_user_model
    from users.models import ParentLinkRequest, StudentParentLink
    
    User = get_user_model()
    
    print("\n" + "="*60)
    print("MANUAL TEST: Parent Link Request Bug Reproduction")
    print("="*60)
    
    # Find or create test users
    try:
        parent = User.objects.get(username='testparent')
        student = User.objects.get(username='teststudent')
        print(f"\nUsing existing users:")
        print(f"  Parent: {parent.username} (ID: {parent.id})")
        print(f"  Student: {student.username} (ID: {student.id})")
    except User.DoesNotExist:
        print("\n⚠ Test users not found. Please create them first:")
        print("  python manage.py createsuperuser")
        return
    
    # Test 1: Create request
    print("\n[1] Creating link request...")
    try:
        request = ParentLinkRequest.objects.create(
            parent=parent,
            student=student,
            message='Manual test',
            status='pending'
        )
        print(f"  ✓ Request created: ID={request.id}")
    except Exception as e:
        print(f"  ✗ Error creating request: {e}")
        return
    
    # Test 2: Verify in database
    print("\n[2] Verifying in database...")
    exists_by_id = ParentLinkRequest.objects.filter(id=request.id).exists()
    exists_by_student = ParentLinkRequest.objects.filter(
        student_id=student.id,
        status='pending'
    ).exists()
    exists_by_student_obj = ParentLinkRequest.objects.filter(
        student=student,
        status='pending'
    ).exists()
    
    print(f"  ✓ Exists by ID: {exists_by_id}")
    print(f"  ✓ Exists by student_id: {exists_by_student}")
    print(f"  ✓ Exists by student object: {exists_by_student_obj}")
    
    if not (exists_by_id and exists_by_student and exists_by_student_obj):
        print("\n  ✗ BUG REPRODUCED: Request not found by all query methods!")
        return
    
    # Test 3: Query as student would
    print("\n[3] Querying as student would...")
    student_requests = list(ParentLinkRequest.objects.filter(
        student_id=student.id,
        status='pending'
    ).select_related('parent', 'student'))
    
    print(f"  ✓ Requests found: {len(student_requests)}")
    print(f"  ✓ Request IDs: {[r.id for r in student_requests]}")
    
    if request.id not in [r.id for r in student_requests]:
        print("\n  ✗ BUG REPRODUCED: Request not found in student query!")
        return
    
    print("\n" + "="*60)
    print("✓ ALL TESTS PASSED - Bug is FIXED!")
    print("="*60 + "\n")
    
    # Cleanup
    request.delete()
    print("✓ Test cleanup completed")


if __name__ == '__main__':
    run_manual_test()

