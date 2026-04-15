from django.urls import path
from .views import (
    CategoryListView,
    SubcategoryListView,
    CourseListView,
    CourseDetailView,
    LessonDetailView,
    enroll_course,
    complete_lesson,
    submit_task,
    buy_points,
    UserTaskAttemptsView,
)

urlpatterns = [
    path('categories/', CategoryListView.as_view(), name='category_list'),
    path('subcategories/', SubcategoryListView.as_view(), name='subcategory_list'),
    path('courses/', CourseListView.as_view(), name='course_list'),
    path('courses/<int:pk>/', CourseDetailView.as_view(), name='course_detail'),
    path('courses/<int:course_id>/enroll/', enroll_course, name='enroll_course'),
    path('lessons/<int:pk>/', LessonDetailView.as_view(), name='lesson_detail'),
    path('lessons/<int:lesson_id>/complete/', complete_lesson, name='complete_lesson'),
    path('tasks/submit/', submit_task, name='submit_task'),
    path('tasks/attempts/', UserTaskAttemptsView.as_view(), name='task_attempts'),
    path('shop/buy_points/', buy_points, name='buy_points'),
]


