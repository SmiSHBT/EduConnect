from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Q, Count
from django.contrib.auth import get_user_model
from django.db import transaction
import json
from .models import (
    Category, Subcategory, Course, Lesson, Task,
    UserCourseProgress, UserLessonProgress, UserTaskAttempt
)
from .serializers import (
    CategorySerializer, SubcategorySerializer, CourseSerializer,
    LessonSerializer, TaskSerializer, UserTaskAttemptSerializer,
    TaskSubmissionSerializer, CourseListSerializer
)
from rest_framework.pagination import PageNumberPagination

User = get_user_model()


class CategoryListView(generics.ListAPIView):
    """List all categories"""
    queryset = Category.objects.annotate(
        subcategories_count=Count('subcategories')
    )
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


class SubcategoryListView(generics.ListAPIView):
    """List subcategories, optionally filtered by category"""
    queryset = Subcategory.objects.select_related('category')
    serializer_class = SubcategorySerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        category_id = self.request.query_params.get('category', None)
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        return queryset


class CourseListView(generics.ListAPIView):
    """List courses with filtering"""
    queryset = Course.objects.filter(is_active=True).select_related('subcategory', 'subcategory__category')
    serializer_class = CourseListSerializer
    pagination_class = PageNumberPagination
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        subcategory_id = self.request.query_params.get('subcategory', None)
        course_type = self.request.query_params.get('type', None)
        
        if subcategory_id:
            queryset = queryset.filter(subcategory_id=subcategory_id)
        if course_type:
            queryset = queryset.filter(course_type=course_type)
        
        return queryset


class CourseDetailView(generics.RetrieveAPIView):
    """Get course details with lessons"""
    queryset = Course.objects.filter(is_active=True).prefetch_related('lessons__tasks')
    serializer_class = CourseSerializer
    permission_classes = [permissions.AllowAny]


class LessonDetailView(generics.RetrieveAPIView):
    """Get lesson details with tasks"""
    queryset = Lesson.objects.prefetch_related('tasks')
    serializer_class = LessonSerializer
    permission_classes = [permissions.IsAuthenticated]

    def retrieve(self, request, *args, **kwargs):
        # Override to enforce enrollment for paid courses
        instance = self.get_object()
        course = instance.course
        if course.course_type == 'paid':
            # check enrollment
            enrolled = UserCourseProgress.objects.filter(user=request.user, course=course, is_enrolled=True).exists()
            if not enrolled:
                return Response({
                    'error': 'You must purchase this course to access lessons',
                    'price_points': course.price_points,
                    'price_money': float(course.price_money),
                    'course_id': course.id,
                    'course_title': course.title,
                }, status=status.HTTP_403_FORBIDDEN)
        return super().retrieve(request, *args, **kwargs)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def enroll_course(request, course_id):
    """Enroll user in a course"""
    try:
        course = Course.objects.get(id=course_id, is_active=True)
    except Course.DoesNotExist:
        return Response({'error': 'Course not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Use a transaction to ensure points deduction + enrollment happen atomically
    with transaction.atomic():
        # Check if course is paid and user has enough points
        if course.course_type == 'paid':
            if request.user.points < course.price_points:
                return Response({'error': 'Insufficient points'}, status=status.HTTP_400_BAD_REQUEST)
            # Deduct points
            request.user.points -= course.price_points
            request.user.save()

        progress, created = UserCourseProgress.objects.get_or_create(
            user=request.user,
            course=course,
            defaults={'is_enrolled': True}
        )
    
    if not created and not progress.is_enrolled:
        progress.is_enrolled = True
        progress.save()
    
    # Return updated user points and course data so frontend can refresh UI
    return Response({
        'message': 'Successfully enrolled in course',
        'course': CourseSerializer(course, context={'request': request}).data,
        'user_points': request.user.points
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def complete_lesson(request, lesson_id):
    """Mark lesson as completed"""
    try:
        lesson = Lesson.objects.get(id=lesson_id)
    except Lesson.DoesNotExist:
        return Response({'error': 'Lesson not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Check if user is enrolled in the course
    course_progress = UserCourseProgress.objects.filter(
        user=request.user,
        course=lesson.course,
        is_enrolled=True
    ).first()
    
    if not course_progress:
        return Response(
            {'error': 'You must enroll in the course first'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Check if all tasks are completed
    total_tasks = lesson.tasks.count()
    completed_tasks = UserTaskAttempt.objects.filter(
        user=request.user,
        task__lesson=lesson,
        is_correct=True
    ).count()
    
    if completed_tasks < total_tasks:
        return Response(
            {'error': 'Complete all tasks to finish the lesson'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Create or update lesson progress
    lesson_progress, created = UserLessonProgress.objects.get_or_create(
        user=request.user,
        lesson=lesson
    )
    
    if not lesson_progress.is_completed:
        lesson_progress.is_completed = True
        lesson_progress.save()
        
        # Award points
        request.user.points += lesson.points_reward
        request.user.lessons_completed += 1
        request.user.update_streak()
        request.user.save()
    
    # Update course progress
    total_lessons = lesson.course.lessons.count()
    completed_lessons = UserLessonProgress.objects.filter(
        user=request.user,
        lesson__course=lesson.course,
        is_completed=True
    ).count()
    
    course_progress.progress_percentage = round((completed_lessons / total_lessons * 100) if total_lessons > 0 else 0)
    if completed_lessons == total_lessons:
        course_progress.is_completed = True
    course_progress.save()
    
    return Response({
        'message': 'Lesson completed',
        'points_earned': lesson.points_reward
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def submit_task(request):
    """Submit task answer"""
    serializer = TaskSubmissionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    
    task_id = serializer.validated_data['task_id']
    user_answer = serializer.validated_data['user_answer']
    
    try:
        task = Task.objects.get(id=task_id)
    except Task.DoesNotExist:
        return Response({'error': 'Task not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Check if user is enrolled
    course_progress = UserCourseProgress.objects.filter(
        user=request.user,
        course=task.lesson.course,
        is_enrolled=True
    ).first()
    
    if not course_progress:
        return Response(
            {'error': 'You must enroll in the course first'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Prevent re-submission if already solved or previously failed once
    if UserTaskAttempt.objects.filter(user=request.user, task=task, is_correct=True).exists():
        return Response({'error': 'Task already solved'}, status=status.HTTP_400_BAD_REQUEST)
    if UserTaskAttempt.objects.filter(user=request.user, task=task, is_correct=False).exists():
        return Response({'error': 'You have already attempted this task and failed; no further attempts allowed.'}, status=status.HTTP_400_BAD_REQUEST)

    # Helper to normalize answers for comparison
    import re
    def normalize_answer(s, task_type):
        if s is None:
            return s
        if task_type == 'code':
            # Remove all whitespace for code comparisons (tolerant to formatting)
            return re.sub(r"\s+", "", s)
        # Default: trim and lowercase for text and multiple choice
        return s.strip().lower()

    # Validate answer
    is_correct = False
    correct_answer = task.correct_answer

    try:
        # Try to parse as JSON for multiple correct answers
        correct_answers = json.loads(correct_answer)
        if isinstance(correct_answers, list):
            user_norm = normalize_answer(user_answer, task.task_type)
            for ans in correct_answers:
                if normalize_answer(ans, task.task_type) == user_norm:
                    is_correct = True
                    break
        else:
            is_correct = normalize_answer(user_answer, task.task_type) == normalize_answer(correct_answers, task.task_type)
    except (json.JSONDecodeError, AttributeError):
        # Single string answer
        is_correct = normalize_answer(user_answer, task.task_type) == normalize_answer(correct_answer, task.task_type)

    # Check acceptable variations if answer is wrong
    if not is_correct and task.acceptable_variations:
        try:
            variations = json.loads(task.acceptable_variations)
            if isinstance(variations, list):
                user_norm = normalize_answer(user_answer, task.task_type)
                for var in variations:
                    if normalize_answer(var, task.task_type) == user_norm:
                        is_correct = True
                        break
        except json.JSONDecodeError:
            pass

    # Create attempt record
    attempt = UserTaskAttempt.objects.create(
        user=request.user,
        task=task,
        user_answer=user_answer,
        is_correct=is_correct,
        points_earned=task.points_reward if is_correct else 0
    )
    
    # Update user statistics
    request.user.tasks_attempted += 1
    if is_correct:
        request.user.tasks_solved += 1
        request.user.points += task.points_reward
        request.user.update_streak()
    request.user.save()
    
    return Response({
        'is_correct': is_correct,
        'points_earned': attempt.points_earned,
        'message': 'Correct!' if is_correct else 'Incorrect. Try again!'
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def buy_points(request):
    """Simulate buying points with money. Accepts either 'usd' (float) or 'points' (int).
    Conversion: 1 USD = 10 points (configurable easily).
    """
    data = request.data
    usd = data.get('usd')
    points = data.get('points')
    try:
        if usd is not None:
            usd_value = float(usd)
            add_points = int(round(usd_value * 10))
        elif points is not None:
            add_points = int(points)
        else:
            return Response({'error': 'Specify usd or points'}, status=status.HTTP_400_BAD_REQUEST)
    except Exception:
        return Response({'error': 'Invalid input'}, status=status.HTTP_400_BAD_REQUEST)

    # simulate payment success
    request.user.points += add_points
    request.user.save()
    return Response({'message': 'Purchase successful', 'added_points': add_points, 'user_points': request.user.points})


class UserTaskAttemptsView(generics.ListAPIView):
    """Get user's task attempts"""
    serializer_class = UserTaskAttemptSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return UserTaskAttempt.objects.filter(
            user=self.request.user
        ).select_related('task', 'task__lesson', 'task__lesson__course')


