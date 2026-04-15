from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Custom User model with additional fields"""
    ROLE_CHOICES = [
        ('student', 'Student'),
        ('admin', 'Admin'),
    ]
    
    INTEREST_CHOICES = [
        ('it', 'IT'),
        ('mathematics', 'Mathematics'),
        ('english', 'English'),
    ]
    
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='student')
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    main_interest = models.CharField(max_length=20, choices=INTEREST_CHOICES, blank=True, null=True)
    points = models.IntegerField(default=0)  # Regular EduCoins (earned)
    premium_edu_coins = models.IntegerField(default=0, help_text='Premium EduCoins purchased with real money')
    current_streak = models.IntegerField(default=0)
    longest_streak = models.IntegerField(default=0)
    last_activity_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_banned = models.BooleanField(default=False)
    
    # Learning statistics
    lessons_completed = models.IntegerField(default=0)
    tasks_solved = models.IntegerField(default=0)
    tasks_attempted = models.IntegerField(default=0)
    total_time_spent = models.IntegerField(default=0)  # in minutes

    
    def update_streak(self):
        """Update user's learning streak"""
        today = timezone.now().date()
        
        if self.last_activity_date:
            days_diff = (today - self.last_activity_date).days
            
            if days_diff == 1:
                # Consecutive day
                self.current_streak += 1
            elif days_diff > 1:
                # Streak broken
                self.current_streak = 1
            # If days_diff == 0, already updated today
        else:
            # First activity
            self.current_streak = 1
        
        if self.current_streak > self.longest_streak:
            self.longest_streak = self.current_streak
        
        self.last_activity_date = today
        self.save()
    
    def calculate_accuracy_rate(self):
        """Calculate task accuracy rate"""
        if self.tasks_attempted == 0:
            return 0
        return round((self.tasks_solved / self.tasks_attempted) * 100, 2)
    
    def is_admin(self):
        return self.role == 'admin'


class UserProfile(models.Model):
    """Extended user profile information"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    achievements_count = models.IntegerField(default=0)
    events_participated = models.IntegerField(default=0)
    events_won = models.IntegerField(default=0)
    
    class Meta:
        db_table = 'user_profiles'
