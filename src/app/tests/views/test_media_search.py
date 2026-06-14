from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import (
    Item,
    MediaTypes,
    Movie,
    Sources,
    Status,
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


class MediaSearchInLibraryTest(TestCase):
    """Test the in-library duplicate detection in search results."""

    def setUp(self):
        """Create a user with a movie in their library."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        # Add a movie to the user's library
        self.item = Item.objects.create(
            media_id="550",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Fight Club",
            image="http://example.com/fightclub.jpg",
        )
        Movie.objects.create(
            item=self.item,
            user=self.user,
            status=Status.COMPLETED.value,
            progress=1,
        )

    @patch("app.providers.services.search")
    def test_search_marks_duplicate_in_library(self, mock_search):
        """Search results with matching titles get in_library=True."""
        mock_search.return_value = {
            "page": 1,
            "total_results": 2,
            "total_pages": 1,
            "results": [
                {
                    "media_id": "550",
                    "title": "Fight Club",
                    "media_type": MediaTypes.MOVIE.value,
                    "source": Sources.TMDB.value,
                    "image": "http://example.com/fc.jpg",
                },
                {
                    "media_id": "999",
                    "title": "Inception",
                    "media_type": MediaTypes.MOVIE.value,
                    "source": Sources.TMDB.value,
                    "image": "http://example.com/inception.jpg",
                },
            ],
        }

        response = self.client.get(
            reverse("search") + "?media_type=movie&q=fight",
        )

        self.assertEqual(response.status_code, 200)
        results = response.context["data"]["results"]
        # First result matches "Fight Club" in the library
        self.assertTrue(results[0]["item"]["in_library"])
        # Second result doesn't match anything
        self.assertFalse(results[1]["item"]["in_library"])

    @patch("app.providers.services.search")
    def test_search_marks_cross_source_duplicate(self, mock_search):
        """A game with the same title as a movie is detected as duplicate."""
        mock_search.return_value = {
            "page": 1,
            "total_results": 1,
            "total_pages": 1,
            "results": [
                {
                    "media_id": "42",
                    "title": "Fight Club",
                    "media_type": MediaTypes.GAME.value,
                    "source": Sources.IGDB.value,
                    "image": "http://example.com/fc_game.jpg",
                },
            ],
        }

        response = self.client.get(
            reverse("search") + "?media_type=game&q=fight",
        )

        self.assertEqual(response.status_code, 200)
        results = response.context["data"]["results"]
        self.assertTrue(results[0]["item"]["in_library"])

    @patch("app.providers.services.search")
    def test_search_empty_results_no_error(self, mock_search):
        """Empty search results don't cause errors."""
        mock_search.return_value = {
            "page": 1,
            "total_results": 0,
            "total_pages": 0,
            "results": [],
        }

        response = self.client.get(
            reverse("search") + "?media_type=movie&q=nonexistent",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["data"]["results"], [])
