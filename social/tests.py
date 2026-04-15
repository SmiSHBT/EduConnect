from django.urls import reverse
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model

User = get_user_model()


class UserSearchTest(APITestCase):
    def setUp(self):
        # create test users
        self.user = User.objects.create_user('searcher', 's@b.com', 'pass')
        self.alice = User.objects.create_user('alice', 'a@b.com', 'pass')
        self.ally = User.objects.create_user('ally', 'ally@b.com', 'pass')
        self.bob = User.objects.create_user('bobby', 'b@b.com', 'pass')
        self.client.force_authenticate(user=self.user)

    def test_search_returns_matching_users(self):
        url = reverse('user_search')
        resp = self.client.get(url, {'q': 'al'})
        self.assertEqual(resp.status_code, 200)
        data = resp.data.get('results', resp.data)
        usernames = [u['username'] for u in data]
        # should include alice and ally, not bob or self
        self.assertIn('alice', usernames)
        self.assertIn('ally', usernames)
        self.assertNotIn('bobby', usernames)
        self.assertNotIn('searcher', usernames)

    def test_empty_query_returns_empty_list(self):
        url = reverse('user_search')
        resp = self.client.get(url, {'q': ''})
        self.assertEqual(resp.status_code, 200)
        data = resp.data.get('results', resp.data)
        self.assertEqual(len(data), 0)