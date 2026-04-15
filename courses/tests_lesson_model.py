from django.test import TestCase
from .models import Lesson, Course, Category, Subcategory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError

class LessonModelTest(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Cat')
        self.sub = Subcategory.objects.create(category=self.cat, name='S')
        self.course = Course.objects.create(subcategory=self.sub, title='C', description='d')

    def test_lesson_requires_mp4_file(self):
        # No file -> validation error
        lesson = Lesson(course=self.course, title='L')
        with self.assertRaises(ValidationError):
            lesson.full_clean()

    def test_lesson_rejects_non_mp4(self):
        badfile = SimpleUploadedFile('video.avi', b'data', content_type='video/x-msvideo')
        lesson = Lesson(course=self.course, title='L', video_file=badfile)
        with self.assertRaises(ValidationError):
            lesson.full_clean()

    def test_lesson_accepts_mp4(self):
        goodfile = SimpleUploadedFile('video.mp4', b'data', content_type='video/mp4')
        lesson = Lesson(course=self.course, title='L', video_file=goodfile)
        # Should not raise
        lesson.full_clean()
