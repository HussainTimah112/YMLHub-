"""
API endpoints for parent-student linking functionality and user profile
"""
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from django.core.exceptions import ValidationError as DjangoValidationError
import json
import logging
import traceback

from .models import CustomUser, ParentLinkRequest, StudentParentLink, UserProfile
from .serializers import UserUpdateSerializer

logger = logging.getLogger(__name__)


# Profile API endpoints (required by existing URLs)
class UpdateUserProfileView(APIView):
    """Update user profile information"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = UserUpdateSerializer(data=request.data, instance=request.user)
        if serializer.is_valid():
            serializer.save()
            return Response({"success": True, "message": "Profile updated successfully"})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@login_required
@csrf_exempt
def update_profile_picture(request):
    """Update user profile picture"""
    if request.method != 'POST':
        return JsonResponse({"success": False, "error": "Method not allowed"}, status=405)
    
    try:
        if 'avatar' in request.FILES:
            profile, created = UserProfile.objects.get_or_create(user=request.user)
            profile.avatar = request.FILES['avatar']
            profile.save()
            return JsonResponse({"success": True, "message": "Profile picture updated successfully"})
        return JsonResponse({"success": False, "error": "No avatar file provided"}, status=400)
    except Exception as e:
        logger.error(f"Error updating profile picture: {str(e)}")
        return JsonResponse({"success": False, "error": f"Failed to update profile picture: {str(e)}"}, status=500)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def validate_student_username(request):
    """
    Validate if a student username exists and is available for linking.
    
    Query params:
        username: str (required) - The student username to validate
    
    Returns:
        {
            "valid": bool,
            "exists": bool,
            "is_student": bool,
            "already_linked": bool,
            "has_pending_request": bool,
            "message": str
        }
    """
    username = request.GET.get('username', '').strip()
    
    if not username:
        return Response({
            "valid": False,
            "exists": False,
            "is_student": False,
            "already_linked": False,
            "has_pending_request": False,
            "message": "Username is required."
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        student = CustomUser.objects.get(username=username, role=CustomUser.Role.STUDENT)
        
        # Check if already linked
        already_linked = StudentParentLink.objects.filter(
            parent=request.user,
            student=student
        ).exists()
        
        # Check if pending request exists
        has_pending_request = ParentLinkRequest.objects.filter(
            parent=request.user,
            student=student,
            status=ParentLinkRequest.Status.PENDING
        ).exists()
        
        if already_linked:
            return Response({
                "valid": False,
                "exists": True,
                "is_student": True,
                "already_linked": True,
                "has_pending_request": False,
                "message": f"You are already linked with {username}."
            })
        
        if has_pending_request:
            return Response({
                "valid": False,
                "exists": True,
                "is_student": True,
                "already_linked": False,
                "has_pending_request": True,
                "message": f"A link request to {username} is already pending."
            })
        
        return Response({
            "valid": True,
            "exists": True,
            "is_student": True,
            "already_linked": False,
            "has_pending_request": False,
            "message": f"✓ Username '{username}' is valid and available."
        })
        
    except CustomUser.DoesNotExist:
        return Response({
            "valid": False,
            "exists": False,
            "is_student": False,
            "already_linked": False,
            "has_pending_request": False,
            "message": f"✗ No student account found with username '{username}'."
        })
    except Exception as e:
        logger.error(f"Error validating username: {e}", exc_info=True)
        return Response({
            "valid": False,
            "exists": False,
            "is_student": False,
            "already_linked": False,
            "has_pending_request": False,
            "message": f"Error validating username: {str(e)}"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def request_student_link_api(request):
    """
    API endpoint to create a parent link request.
    ALWAYS returns JSON, even on errors.
    
    ONE-WAY ONLY: This endpoint only allows PARENTS to send requests to STUDENTS.
    Students CANNOT use this endpoint to send requests to parents.
    
    Request body:
        {
            "student_username": str (required),
            "message": str (optional)
        }
    
    Returns:
        {
            "success": bool,
            "request_id": int (if successful),
            "message": str,
            "error": str (if failed)
        }
    """
    # Wrap ENTIRE function to ensure we ALWAYS return JSON
    try:
        # Step 1: Check authentication
        if not request.user.is_authenticated:
            logger.warning("API: Unauthenticated request attempt")
            return Response(
                {"success": False, "error": "Authentication required. Please log in."},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Step 2: Check user role - ONLY parents allowed
        if request.user.role != "parent":
            logger.warning(f"API: User {request.user.username} (role: {request.user.role}) attempted to create link request")
            return Response(
                {
                    "success": False, 
                    "error": "Only parents can send link requests. Students cannot request links to parents."
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Step 3: Parse request data safely
        try:
            # Try DRF parsed data first
            if hasattr(request, 'data') and request.data:
                data = request.data
            else:
                # Fallback to manual JSON parsing
                body = request.body
                if isinstance(body, bytes):
                    body = body.decode('utf-8')
                if body:
                    data = json.loads(body)
                else:
                    data = {}
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            logger.error(f"API: JSON parsing error: {e}")
            return Response(
                {"success": False, "error": "Invalid request format. Expected JSON with 'student_username' field."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Step 4: Extract and validate student username
        student_username = (data.get('student_username') or '').strip()
        message = (data.get('message') or '').strip()
        
        if not student_username:
            logger.warning("API: Missing student_username in request")
            return Response(
                {"success": False, "error": "Student username is required."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        logger.info(f"API: Processing link request from parent {request.user.username} to student {student_username}")
        
        # Step 5: Get student from database
        try:
            student = CustomUser.objects.get(username=student_username, role=CustomUser.Role.STUDENT)
            logger.info(f"API: Found student {student.username} (ID: {student.id})")
        except CustomUser.DoesNotExist:
            logger.warning(f"API: Student '{student_username}' not found")
            return Response(
                {
                    "success": False,
                    "error": f"Student username '{student_username}' not found. Please check the username and try again."
                },
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"API: Error fetching student: {e}", exc_info=True)
            return Response(
                {"success": False, "error": f"Error validating student account: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Step 6: Check if already linked
        try:
            if StudentParentLink.objects.filter(parent=request.user, student=student).exists():
                logger.info(f"API: Parent {request.user.username} already linked with {student.username}")
                return Response({
                    "success": False,
                    "error": f"You are already linked with {student_username}."
                }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"API: Error checking existing link: {e}", exc_info=True)
            return Response(
                {"success": False, "error": "Error checking existing link. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Step 7: Create or update request with transaction
        from django.db import transaction
        from django.core.exceptions import ValidationError as DjangoValidationError
        
        try:
            with transaction.atomic():
                # Get or create request
                try:
                    link_request, created = ParentLinkRequest.objects.get_or_create(
                        parent=request.user,
                        student=student,
                        defaults={
                            'message': message,
                            'status': ParentLinkRequest.Status.PENDING
                        }
                    )
                    logger.info(f"API: get_or_create result - created={created}, request_id={link_request.id}")
                except DjangoValidationError as ve:
                    # Handle model validation errors
                    error_msg = str(ve)
                    if hasattr(ve, 'message_dict'):
                        error_msg = '; '.join([f"{k}: {', '.join(v)}" for k, v in ve.message_dict.items()])
                    logger.error(f"API: Validation error creating request: {error_msg}")
                    return Response(
                        {"success": False, "error": f"Validation error: {error_msg}"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Update if request already exists
                if not created:
                    try:
                        if link_request.status != ParentLinkRequest.Status.PENDING:
                            link_request.status = ParentLinkRequest.Status.PENDING
                            link_request.message = message
                            link_request.responded_at = None
                            link_request.save(update_fields=['status', 'message', 'responded_at'])
                            logger.info(f"API: Reset existing request {link_request.id} to pending")
                        elif link_request.message != message:
                            link_request.message = message
                            link_request.save(update_fields=['message'])
                            logger.info(f"API: Updated message for request {link_request.id}")
                    except DjangoValidationError as ve:
                        error_msg = str(ve)
                        if hasattr(ve, 'message_dict'):
                            error_msg = '; '.join([f"{k}: {', '.join(v)}" for k, v in ve.message_dict.items()])
                        logger.error(f"API: Validation error updating request: {error_msg}")
                        return Response(
                            {"success": False, "error": f"Validation error: {error_msg}"},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                
                # Refresh from database
                try:
                    link_request.refresh_from_db()
                except Exception as e:
                    logger.error(f"API: Error refreshing request: {e}", exc_info=True)
                    return Response(
                        {"success": False, "error": "Error refreshing request data. Please try again."},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR
                    )
                
                # Verify it was saved correctly
                try:
                    verify_by_id = ParentLinkRequest.objects.filter(id=link_request.id, status=ParentLinkRequest.Status.PENDING).exists()
                    verify_by_student = ParentLinkRequest.objects.filter(
                        parent=request.user,
                        student=student,
                        status=ParentLinkRequest.Status.PENDING
                    ).exists()
                    verify_by_student_id = ParentLinkRequest.objects.filter(
                        parent_id=request.user.id,
                        student_id=student.id,
                        status=ParentLinkRequest.Status.PENDING
                    ).exists()
                    
                    logger.info(f"API Verification - By ID: {verify_by_id}, By Student: {verify_by_student}, By Student ID: {verify_by_student_id}")
                    
                    if not (verify_by_id or verify_by_student or verify_by_student_id):
                        logger.error(f"API: CRITICAL - Request {link_request.id} was not saved correctly! All verification methods failed!")
                        return Response(
                            {"success": False, "error": "There was an error saving your request. Please try again."},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR
                        )
                    
                    # Verify student can see the request
                    student_can_see = ParentLinkRequest.objects.filter(
                        student=student,
                        status=ParentLinkRequest.Status.PENDING
                    ).exists()
                    student_can_see_by_id = ParentLinkRequest.objects.filter(
                        student_id=student.id,
                        status=ParentLinkRequest.Status.PENDING
                    ).exists()
                    
                    logger.info(f"API: Student visibility check - By student object: {student_can_see}, By student_id: {student_can_see_by_id}")
                    
                    # Return success response
                    return Response({
                        "success": True,
                        "request_id": link_request.id,
                        "message": f"✓ Link request sent to {student_username}! The student will receive a notification to accept the request.",
                        "request": {
                            "id": link_request.id,
                            "parent_username": link_request.parent.username,
                            "student_username": link_request.student.username,
                            "message": link_request.message or "",
                            "status": link_request.status,
                            "requested_at": link_request.requested_at.isoformat()
                        }
                    }, status=status.HTTP_201_CREATED)
                    
                except Exception as e:
                    logger.error(f"API: Error verifying request: {e}", exc_info=True)
                    return Response(
                        {"success": False, "error": "Error verifying request. Please check if it was created successfully."},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR
                    )
                    
        except Exception as e:
            logger.error(f"API: Unexpected error in transaction: {str(e)}", exc_info=True)
            logger.error(f"API: Traceback: {traceback.format_exc()}")
            return Response(
                {"success": False, "error": f"An error occurred while creating the request: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
    except Exception as e:
        # Catch-ALL for ANY unexpected errors - ALWAYS return JSON
        error_trace = traceback.format_exc()
        logger.error(f"API: CRITICAL ERROR in request_student_link_api: {str(e)}")
        logger.error(f"API: Full traceback:\n{error_trace}")
        
        # Always return JSON, never HTML
        return Response(
            {
                "success": False,
                "error": "An unexpected server error occurred. Please try again or contact support.",
                "details": str(e) if logger.level <= logging.DEBUG else None
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_parent_link_requests(request):
    """
    Get pending parent link requests for the current user.
    
    For students: Returns requests sent to them
    For parents: Returns requests they sent
    
    Returns:
        {
            "requests": [list of request objects],
            "count": int
        }
    """
    try:
        if request.user.role == "student":
            # Get requests sent to this student
            requests = ParentLinkRequest.objects.filter(
                student=request.user,
                status=ParentLinkRequest.Status.PENDING
            ).select_related('parent', 'student').order_by('-requested_at')
        elif request.user.role == "parent":
            # Get requests sent by this parent
            requests = ParentLinkRequest.objects.filter(
                parent=request.user,
                status=ParentLinkRequest.Status.PENDING
            ).select_related('parent', 'student').order_by('-requested_at')
        else:
            return Response(
                {"error": "This endpoint is only available for students and parents."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        requests_data = []
        for req in requests:
            requests_data.append({
                "id": req.id,
                "parent_username": req.parent.username,
                "student_username": req.student.username,
                "message": req.message or "",
                "status": req.status,
                "requested_at": req.requested_at.isoformat()
            })
        
        return Response({
            "requests": requests_data,
            "count": len(requests_data)
        })
    except Exception as e:
        logger.error(f"Error getting link requests: {e}", exc_info=True)
        return Response(
            {"error": "An error occurred while fetching requests."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_link_status(request, request_id):
    """
    Check the status of a specific link request.
    
    Returns:
        {
            "id": int,
            "status": str,
            "parent_username": str,
            "student_username": str,
            "requested_at": str,
            "responded_at": str (if responded)
        }
    """
    try:
        link_request = ParentLinkRequest.objects.select_related('parent', 'student').get(id=request_id)
        
        # Verify user has access to this request
        if request.user.role == "student":
            if link_request.student != request.user:
                return Response(
                    {"error": "You don't have permission to view this request."},
                    status=status.HTTP_403_FORBIDDEN
                )
        elif request.user.role == "parent":
            if link_request.parent != request.user:
                return Response(
                    {"error": "You don't have permission to view this request."},
                    status=status.HTTP_403_FORBIDDEN
                )
        else:
            return Response(
                {"error": "You don't have permission to view this request."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        return Response({
            "id": link_request.id,
            "status": link_request.status,
            "parent_username": link_request.parent.username,
            "student_username": link_request.student.username,
            "requested_at": link_request.requested_at.isoformat(),
            "responded_at": link_request.responded_at.isoformat() if link_request.responded_at else None
        })
    except ParentLinkRequest.DoesNotExist:
        return Response(
            {"error": "Request not found."},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.error(f"Error checking link status: {e}", exc_info=True)
        return Response(
            {"error": "An error occurred while checking request status."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
