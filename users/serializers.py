from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from .models import User, UserProfile


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['achievements_count', 'events_participated', 'events_won']


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    accuracy_rate = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'role', 'is_staff', 'bio', 'avatar', 'avatar_url', 'main_interest', 'points',
            'premium_edu_coins', 'current_streak', 'longest_streak', 'lessons_completed',
            'tasks_solved', 'tasks_attempted', 'total_time_spent',
            'accuracy_rate', 'created_at', 'profile'
        ]
        read_only_fields = [
            'id', 'role', 'points', 'premium_edu_coins', 'current_streak', 'longest_streak',
            'is_staff',
            'lessons_completed', 'tasks_solved', 'tasks_attempted',
            'total_time_spent', 'created_at'
        ]
    
    def get_accuracy_rate(self, obj):
        return obj.calculate_accuracy_rate()
    
    def get_avatar_url(self, obj):
        """Always return avatar URL if avatar exists"""
        if obj.avatar:
            request = self.context.get('request')
            if request:
                try:
                    return request.build_absolute_uri(obj.avatar.url)
                except Exception:
                    # Fallback if build_absolute_uri fails
                    return obj.avatar.url
            else:
                # No request context, return relative URL
                return obj.avatar.url if obj.avatar else None
        return None


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password_confirm', 'first_name', 'last_name', 'main_interest']
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            main_interest=validated_data.get('main_interest', ''),
        )
        # Use get_or_create to avoid IntegrityError if a profile
        # was already created by a post_save signal or another process
        UserProfile.objects.get_or_create(user=user)
        return user


class UserPublicSerializer(serializers.ModelSerializer):
    """Serializer for public user information"""
    accuracy_rate = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()
    bio = serializers.CharField(read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'avatar', 'avatar_url', 'bio', 'main_interest', 'points',
            'current_streak', 'longest_streak', 'lessons_completed',
            'tasks_solved', 'accuracy_rate', 'created_at'
        ]
    
    def get_accuracy_rate(self, obj):
        return obj.calculate_accuracy_rate()
    
    def get_avatar_url(self, obj):
        """Always return avatar URL if avatar exists, ensuring all users can see avatars"""
        if obj.avatar:
            request = self.context.get('request')
            if request:
                try:
                    return request.build_absolute_uri(obj.avatar.url)
                except Exception:
                    # Fallback if build_absolute_uri fails
                    return obj.avatar.url
            else:
                # No request context, return relative URL
                return obj.avatar.url if obj.avatar else None
        return None


