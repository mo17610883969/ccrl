from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import (
    Item,
    MediaTypes,
    Movie,
    Sources,
)


class MediaSearchViewTests(TestCase):
    """Test the media search view."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

    @patch("app.providers.services.search")
    def test_media_search_view(self, mock_search):
        """Test the media search view."""
        mock_search.return_value = {
            "page": 1,
            "total_results": 1,
            "total_pages": 1,
            "results": [
                {
                    "media_id": "238",
                    "title": "Test Movie",
                    "media_type": MediaTypes.MOVIE.value,
                    "source": Sources.TMDB.value,
                    "image": "http://example.com/image.jpg",
                },
            ],
        }

        response = self.client.get(
            reverse("search") + "?media_type=movie&q=test",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app/search.html")

        self.user.refresh_from_db()
        self.assertEqual(self.user.last_search_type, MediaTypes.MOVIE.value)

        mock_search.assert_called_once_with(
            MediaTypes.MOVIE.value,
            "test",
            1,
            Sources.TMDB.value,
        )

    @patch("app.providers.services.search")
    def test_search_flags_existing_library_titles(self, mock_search):
        """Cross-source duplicates are flagged as already in the library."""
        # User already tracks a movie called "Test Movie" via TMDB.
        movie_item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Test Movie",
            image="http://example.com/movie.jpg",
        )
        Movie.objects.create(item=movie_item, user=self.user)

        # Searching games returns a same-named game plus an unrelated one.
        mock_search.return_value = {
            "page": 1,
            "total_results": 2,
            "total_pages": 1,
            "results": [
                {
                    "media_id": "500",
                    "title": "Test Movie",
                    "media_type": MediaTypes.GAME.value,
                    "source": Sources.IGDB.value,
                    "image": "http://example.com/game.jpg",
                },
                {
                    "media_id": "501",
                    "title": "Unrelated Game",
                    "media_type": MediaTypes.GAME.value,
                    "source": Sources.IGDB.value,
                    "image": "http://example.com/game2.jpg",
                },
            ],
        }

        response = self.client.get(
            reverse("search") + "?media_type=game&q=test",
        )

        self.assertEqual(response.status_code, 200)
        results = response.context["data"]["results"]
        # The same-named movie flags the game result as already in library...
        self.assertTrue(results[0]["in_library"])
        # ...while the game itself is not directly tracked.
        self.assertIsNone(results[0]["media"])
        # The unrelated game is not flagged.
        self.assertFalse(results[1]["in_library"])
