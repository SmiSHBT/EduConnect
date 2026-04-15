from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Category(models.Model):
    """Course categories: Mathematics, English, IT"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'categories'
        verbose_name_plural = 'Categories'
    
    def __str__(self):
        return self.name


class Subcategory(models.Model):
    """Subcategories within a category (e.g., Front-end, Back-end in IT)"""
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='subcategories')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'subcategories'
        verbose_name_plural = 'Subcategories'
        unique_together = ['category', 'name']
    
    def __str__(self):
        return f"{self.category.name} - {self.name}"


class Course(models.Model):
    """Course model"""
    COURSE_TYPE_CHOICES = [
        ('free', 'Free'),
        ('paid', 'Paid'),
    ]
    
    subcategory = models.ForeignKey(Subcategory, on_delete=models.CASCADE, related_name='courses')
    title = models.CharField(max_length=200)
    description = models.TextField()
    course_type = models.CharField(max_length=10, choices=COURSE_TYPE_CHOICES, default='free')
    price_points = models.IntegerField(default=0)  # Points required for paid courses
    price_money = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    thumbnail = models.ImageField(upload_to='course_thumbnails/', blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_courses')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'courses'
    
    def __str__(self):
        return self.title


class Lesson(models.Model):
    """Lesson within a course"""
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    video_url = models.URLField(blank=True, null=True)
    video_file = models.FileField(upload_to='lesson_videos/', blank=True, null=True)
    text_content = models.TextField(blank=True)

    def clean(self):
        """Ensure that lessons have an uploaded MP4 video file.
        Admins must upload an MP4 file; external video URLs are not accepted for lessons."""
        from django.core.exceptions import ValidationError
        import os

        super().clean()

        # Only allow lessons with an uploaded file; require file on save
        if not self.video_file:
            raise ValidationError({'video_file': 'A video file (MP4) is required for lessons.'})

        # Validate MP4 extension
        name = getattr(self.video_file, 'name', '')
        ext = os.path.splitext(name)[1].lower()
        if ext != '.mp4':
            raise ValidationError({'video_file': 'Only MP4 video files are accepted.'})
    learning_objectives = models.TextField(blank=True)
    order = models.IntegerField(default=0)
    estimated_duration = models.IntegerField(default=30)  # in minutes
    points_reward = models.IntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'lessons'
        ordering = ['order']
        unique_together = ['course', 'order']
    
    def __str__(self):
        return f"{self.course.title} - {self.title}"


class Task(models.Model):
    """Task within a lesson"""
    TASK_TYPE_CHOICES = [
        ('code', 'Code'),
        ('text', 'Text'),
        ('multiple_choice', 'Multiple Choice'),
    ]
    
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    description = models.TextField()
    task_type = models.CharField(max_length=20, choices=TASK_TYPE_CHOICES, default='text')
    correct_answer = models.TextField()  # JSON string for multiple answers/variations
    acceptable_variations = models.TextField(blank=True)  # JSON string for variations
    points_reward = models.IntegerField(default=5)
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'tasks'
        ordering = ['order']
        unique_together = ['lesson', 'order']
    
    def __str__(self):
        return f"{self.lesson.title} - {self.title}"


class UserCourseProgress(models.Model):
    """Track user progress in courses"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='course_progress')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='user_progress')
    is_enrolled = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)
    progress_percentage = models.IntegerField(default=0)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'user_course_progress'
        unique_together = ['user', 'course']
    
    def __str__(self):
        return f"{self.user.username} - {self.course.title}"


class UserLessonProgress(models.Model):
    """Track user progress in lessons"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lesson_progress')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='user_progress')
    is_completed = models.BooleanField(default=False)
    time_spent = models.IntegerField(default=0)  # in minutes
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'user_lesson_progress'
        unique_together = ['user', 'lesson']
    
    def __str__(self):
        return f"{self.user.username} - {self.lesson.title}"


class UserTaskAttempt(models.Model):
    """Track user task attempts"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='task_attempts')
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='user_attempts')
    user_answer = models.TextField()
    is_correct = models.BooleanField(default=False)
    points_earned = models.IntegerField(default=0)
    attempted_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'user_task_attempts'
        ordering = ['-attempted_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.task.title} - {'Correct' if self.is_correct else 'Incorrect'}"


