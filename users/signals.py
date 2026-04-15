from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User, UserProfile


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create UserProfile when a User is created"""
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Save UserProfile when User is saved"""
    if hasattr(instance, 'profile'):
        instance.profile.save()


@receiver(post_save, sender=User)
def set_admin_role_for_staff(sender, instance, **kwargs):
    """Automatically set role to 'admin' when is_staff is True"""
    # Keep role and is_staff in sync both ways. Use QuerySet.update to avoid
    # triggering recursive save signals.
    if instance.is_staff and instance.role != 'admin':
        User.objects.filter(pk=instance.pk).update(role='admin')
    if instance.role == 'admin' and not instance.is_staff:
        User.objects.filter(pk=instance.pk).update(is_staff=True)

