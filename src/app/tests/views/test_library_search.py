from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import (
    TV,
    Item,
    MediaTypes,
    Movie,
    Season,
    Sources,
    Status,
)
from app.templatetags import app_tags
from app.views import LIBRARY_SEARCH_RESULT_LIMIT


class LibrarySearchViewTests(TestCase):
    """Tests for the navbar library quick-search view."""

    def setUp(self):
        """Create two users and log the first one in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.other_credentials = {"username": "other", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.other_user = get_user_model().objects.create_user(
            **self.other_credentials,
        )
        self.client.login(**self.credentials)

    def _create_movie(self, user, media_id, title):
        """Create an Item and a Movie tracking row for the given user."""
        item = Item.objects.create(
            media_id=media_id,
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title=title,
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(item=item, user=user, status=Status.COMPLETED.value)
        return item

    def _search(self, query):
        """Perform a library search request with the given query string."""
        return self.client.get(reverse("library_search") + f"?q={query}")

    def test_empty_query_returns_no_results(self):
        """An empty query returns an empty result set without searching."""
        self._create_movie(self.user, "1", "Inception")
        response = self._search("")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"results": []})

    def test_missing_query_returns_no_results(self):
        """A missing q parameter returns an empty result set."""
        self._create_movie(self.user, "1", "Inception")
        response = self.client.get(reverse("library_search"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])

    def test_whitespace_query_returns_no_results(self):
        """A whitespace-only query is treated as empty."""
        self._create_movie(self.user, "1", "Inception")
        response = self._search("%20%20")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])

    def test_matches_own_tracked_media(self):
        """A partial title matches the user's own tracked item."""
        item = self._create_movie(self.user, "1", "Inception")
        response = self._search("incep")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0],
            {
                "media_type": MediaTypes.MOVIE.value,
                "title": "Inception",
                "url": app_tags.media_url(item),
            },
        )

    def test_match_is_case_insensitive(self):
        """Matching ignores case (icontains)."""
        self._create_movie(self.user, "1", "Inception")
        results = self._search("INCEP").json()["results"]
        self.assertEqual(len(results), 1)

    def test_does_not_return_other_users_media(self):
        """Only the requesting user's items are returned for a shared term."""
        self._create_movie(self.user, "1", "Shared Public Film")
        self._create_movie(self.other_user, "2", "Shared Secret Film")

        results = self._search("shared").json()["results"]
        titles = [result["title"] for result in results]
        self.assertEqual(titles, ["Shared Public Film"])

    def test_other_user_only_item_is_never_returned(self):
        """An item tracked solely by another user must not surface."""
        item = Item.objects.create(
            media_id="50",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Other Only",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.other_user,
            status=Status.COMPLETED.value,
        )
        results = self._search("other").json()["results"]
        self.assertEqual(results, [])

    def test_aggregates_across_media_types(self):
        """Results span every enabled media type that matches."""
        self._create_movie(self.user, "1", "Cross Title Movie")
        tv_item = Item.objects.create(
            media_id="300",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Cross Title Show",
            image="http://example.com/image.jpg",
        )
        TV.objects.create(item=tv_item, user=self.user, status=Status.COMPLETED.value)

        results = self._search("cross").json()["results"]
        media_types = {result["media_type"] for result in results}
        self.assertEqual(media_types, {MediaTypes.MOVIE.value, MediaTypes.TV.value})

    def test_excludes_season_and_episode(self):
        """Season/episode tracking rows are never returned."""
        tv_item = Item.objects.create(
            media_id="200",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Excluded Show",
            image="http://example.com/image.jpg",
        )
        tv = TV.objects.create(
            item=tv_item,
            user=self.user,
            status=Status.COMPLETED.value,
        )
        season_item = Item.objects.create(
            media_id="200",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Excluded Show",
            image="http://example.com/image.jpg",
            season_number=1,
        )
        Season.objects.create(
            item=season_item,
            user=self.user,
            related_tv=tv,
            status=Status.COMPLETED.value,
        )

        results = self._search("excluded").json()["results"]
        media_types = [result["media_type"] for result in results]
        self.assertIn(MediaTypes.TV.value, media_types)
        self.assertNotIn(MediaTypes.SEASON.value, media_types)
        self.assertNotIn(MediaTypes.EPISODE.value, media_types)

    def test_deduplicates_repeated_item(self):
        """An item tracked multiple times (repeats) appears only once."""
        item = self._create_movie(self.user, "1", "Repeated Movie")
        Movie.objects.create(
            item=item,
            user=self.user,
            status=Status.COMPLETED.value,
        )

        results = self._search("repeated").json()["results"]
        self.assertEqual(len(results), 1)

    def test_respects_result_limit(self):
        """No more than LIBRARY_SEARCH_RESULT_LIMIT results are returned."""
        for i in range(LIBRARY_SEARCH_RESULT_LIMIT + 5):
            self._create_movie(self.user, str(1000 + i), f"Limited Movie {i}")

        results = self._search("limited").json()["results"]
        self.assertEqual(len(results), LIBRARY_SEARCH_RESULT_LIMIT)

    def test_requires_login(self):
        """Anonymous users are redirected to log in."""
        self.client.logout()
        response = self.client.get(reverse("library_search") + "?q=test")
        self.assertEqual(response.status_code, 302)
