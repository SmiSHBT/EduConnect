from django.urls import reverse
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from .models import Event, EventParticipant
from achievements.models import Achievement, UserAchievement

User = get_user_model()


class EventRatingTest(APITestCase):
    def setUp(self):
        # create admin and participants
        self.admin = User.objects.create_user('admin', 'a@b.com', 'pass', role='admin', is_staff=True)
        self.u1 = User.objects.create_user('p1', 'p1@b.com', 'pass')
        self.u2 = User.objects.create_user('p2', 'p2@b.com', 'pass')

        # create badge achievement
        self.badge = Achievement.objects.create(title='Top Event', description='Top participant', points_reward=50)

        # create event already ended
        now = timezone.now()
        self.event = Event.objects.create(
            title='Test Event', description='desc', event_type='speed',
            start_date=now - timedelta(days=2), end_date=now - timedelta(days=1),
            points_reward=100, created_by=self.admin, is_active=True, badge=self.badge
        )

        # create tasks
        from .models import EventTask
        EventTask.objects.create(event=self.event, title='T1', max_points=10)

        # participants
        EventParticipant.objects.create(event=self.event, user=self.u1)
        EventParticipant.objects.create(event=self.event, user=self.u2)

        self.client.force_authenticate(user=self.admin)

    def test_rate_event_and_award_winner(self):
        url = reverse('rate_event', kwargs={'event_id': self.event.id})
        payload = {
            'ratings': [
                {'participant_id': EventParticipant.objects.get(event=self.event, user=self.u1).id, 'score': 80},
                {'participant_id': EventParticipant.objects.get(event=self.event, user=self.u2).id, 'score': 90},
            ]
        }
        resp = self.client.post(url, payload, format='json')
        self.assertEqual(resp.status_code, 200)
        winners = resp.data.get('winners', [])
        self.assertTrue(any(w['user_id'] == self.u2.id for w in winners))

        # Check participant updated
        p2 = EventParticipant.objects.get(event=self.event, user=self.u2)
        self.assertTrue(p2.is_winner)
        self.assertEqual(p2.points_earned, self.event.points_reward)

        # Check user points and achievement
        u2 = User.objects.get(id=self.u2.id)
        self.assertGreaterEqual(u2.points, self.event.points_reward + self.badge.points_reward)
        self.assertTrue(UserAchievement.objects.filter(user=u2, achievement=self.badge).exists())
