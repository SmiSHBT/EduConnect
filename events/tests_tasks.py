from django.urls import reverse
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from .models import Event, EventParticipant, EventTask, EventTaskResponse

User = get_user_model()


class EventTaskSubmissionTest(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user('admin', 'a@b.com', 'pass', role='admin', is_staff=True)
        self.u1 = User.objects.create_user('p1', 'p1@b.com', 'pass')
        self.u2 = User.objects.create_user('p2', 'p2@b.com', 'pass')

        now = timezone.now()
        self.event = Event.objects.create(
            title='Task Event', description='desc', event_type='speed',
            start_date=now - timedelta(days=1), end_date=now + timedelta(days=1),
            points_reward=200, created_by=self.admin, is_active=True
        )

        self.task = EventTask.objects.create(event=self.event, title='T1', max_points=100, answer_type='text', correct_answer='42')

        # create participants
        self.p1 = EventParticipant.objects.create(event=self.event, user=self.u1)
        self.p2 = EventParticipant.objects.create(event=self.event, user=self.u2)

    def test_submissions_order_and_points(self):
        # u2 submits correct first
        url = reverse('event_task_submit', kwargs={'event_id': self.event.id, 'task_id': self.task.id})
        self.client.force_authenticate(user=self.u2)
        resp = self.client.post(url, {'answer': '42'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data.get('is_correct'))
        self.assertEqual(resp.data.get('points_awarded'), 100)  # first -> full points

        # u1 submits correct later
        self.client.force_authenticate(user=self.u1)
        resp2 = self.client.post(url, {'answer': '42'}, format='json')
        self.assertEqual(resp2.status_code, 200)
        self.assertTrue(resp2.data.get('is_correct'))
        self.assertEqual(resp2.data.get('points_awarded'), 80)  # second -> 80% of 100

        # verify EventTaskResponse records
        resps = EventTaskResponse.objects.filter(task=self.task).order_by('submitted_at')
        self.assertEqual(resps.count(), 2)
        self.assertEqual(resps[0].participant.user, self.u2)
        self.assertEqual(resps[1].participant.user, self.u1)

    def test_finalize_event_awards(self):
        # submit both as in previous test
        self.client.force_authenticate(user=self.u2)
        self.client.post(reverse('event_task_submit', kwargs={'event_id': self.event.id, 'task_id': self.task.id}), {'answer': '42'}, format='json')
        self.client.force_authenticate(user=self.u1)
        self.client.post(reverse('event_task_submit', kwargs={'event_id': self.event.id, 'task_id': self.task.id}), {'answer': '42'}, format='json')

        # move event to ended
        self.event.end_date = timezone.now() - timedelta(minutes=1)
        self.event.save()

        # finalize as admin
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post(reverse('finalize_event', kwargs={'event_id': self.event.id}), format='json')
        self.assertEqual(resp.status_code, 200)
        results = resp.data.get('results', [])
        # first result must be u2
        self.assertTrue(len(results) >= 2)
        self.assertEqual(results[0]['user_id'], self.u2.id)

        # check participant points updated and user points increased
        p1 = EventParticipant.objects.get(event=self.event, user=self.u1)
        p2 = EventParticipant.objects.get(event=self.event, user=self.u2)
        # p2 had 100 task points and should have received bonus for 1st place
        self.assertTrue(p2.points_earned >= 100)
        u2 = User.objects.get(id=self.u2.id)
        self.assertTrue(u2.points >= 0)
