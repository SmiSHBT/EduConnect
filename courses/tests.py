from django.urls import reverse
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from .models import Course, Subcategory, Category, Lesson, Task, UserCourseProgress, UserTaskAttempt

User = get_user_model()


class CourseAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('tester', 'a@b.com', 'pass')
        self.cat = Category.objects.create(name='TestCat')
        self.subcat = Subcategory.objects.create(category=self.cat, name='Sub1')
        self.course = Course.objects.create(subcategory=self.subcat, title='C1', description='desc')
        self.lesson = Lesson.objects.create(course=self.course, title='L1', description='ldesc')

    def test_course_detail_includes_lessons(self):
        # reverse by the URL name defined in app urls
        url = reverse('course_detail', kwargs={'pk': self.course.id})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('lessons', resp.data)
        self.assertEqual(len(resp.data['lessons']), 1)
        self.assertEqual(resp.data['lessons'][0]['title'], 'L1')


class TaskSubmissionTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('tasker', 't@b.com', 'pass')
        self.cat = Category.objects.create(name='TestCat')
        self.subcat = Subcategory.objects.create(category=self.cat, name='Sub1')
        self.course = Course.objects.create(subcategory=self.subcat, title='C1', description='desc')
        # Create a lesson with an MP4 file for validation
        from django.core.files.uploadedfile import SimpleUploadedFile
        video = SimpleUploadedFile('video.mp4', b'fake mp4 data', content_type='video/mp4')
        self.lesson = Lesson.objects.create(course=self.course, title='L1', description='ldesc', video_file=video)
        # enroll user in course
        UserCourseProgress.objects.create(user=self.user, course=self.course, is_enrolled=True)
        # For DRF JWT-based auth, use force_authenticate in tests
        self.client.force_authenticate(user=self.user)

    def test_correct_code_submission(self):
        task = Task.objects.create(lesson=self.lesson, title='T1', description='d', task_type='code', correct_answer="if x == 1:\n    print('YES')", order=1)
        resp = self.client.post(reverse('submit_task'), {'task_id': task.id, 'user_answer': "if x==1:print('YES')"}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['is_correct'])
        self.assertEqual(resp.data['points_earned'], task.points_reward)
        # attempt should be recorded
        self.assertTrue(UserTaskAttempt.objects.filter(user=self.user, task=task, is_correct=True).exists())
        # user points updated
        u = User.objects.get(id=self.user.id)
        self.assertGreaterEqual(u.points, task.points_reward)

    def test_block_after_incorrect_attempt(self):
        task = Task.objects.create(lesson=self.lesson, title='T2', description='d', task_type='text', correct_answer='answer')
        # first, incorrect submission
        resp1 = self.client.post(reverse('submit_task'), {'task_id': task.id, 'user_answer': 'wrong'}, format='json')
        self.assertEqual(resp1.status_code, 200)
        self.assertFalse(resp1.data['is_correct'])
        self.assertTrue(UserTaskAttempt.objects.filter(user=self.user, task=task, is_correct=False).exists())
        # lesson detail should show this task as blocked
        resp_lesson = self.client.get(reverse('lesson_detail', kwargs={'pk': self.lesson.id}))
        self.assertEqual(resp_lesson.status_code, 200)
        tasks = resp_lesson.data.get('tasks', [])
        self.assertTrue(any(t['id'] == task.id and t.get('is_blocked') for t in tasks))
        # second submission (even if correct) should be blocked
        resp2 = self.client.post(reverse('submit_task'), {'task_id': task.id, 'user_answer': 'answer'}, format='json')
        self.assertEqual(resp2.status_code, 400)
        # error payload may vary, ensure message contains phrase
        self.assertIn('already attempted', str(resp2.data).lower())

