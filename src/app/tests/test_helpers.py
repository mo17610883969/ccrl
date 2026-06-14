from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.http import HttpRequest
from django.test import TestCase, override_settings

from app.helpers import (
    _normalize_title,
    build_absolute_app_url,
    enrich_items_with_user_data,
    form_error_messages,
    get_configured_app_url,
    mark_in_library_duplicates,
    minutes_to_hhmm,
    redirect_back,
)
from app.models import Game, Item, MediaTypes, Movie, Sources, Status


class HelpersTest(TestCase):
    """Test helper functions."""

    def test_minutes_to_hhmm(self):
        """Test conversion of minutes to HH:MM format."""
        # Test minutes only
        self.assertEqual(minutes_to_hhmm(30), "30min")

        # Test hours and minutes
        self.assertEqual(minutes_to_hhmm(90), "1h 30min")
        self.assertEqual(minutes_to_hhmm(125), "2h 05min")

        # Test zero
        self.assertEqual(minutes_to_hhmm(0), "0min")

    @override_settings(URLS=["https://yamtrack.example.com:8924"])
    def test_get_configured_app_url_from_urls(self):
        """Test configured public origin from URLS."""
        self.assertEqual(
            get_configured_app_url(),
            "https://yamtrack.example.com:8924",
        )

    @override_settings(URLS=["https://yamtrack.example.com"])
    def test_build_absolute_app_url_uses_configured_origin(self):
        """Test absolute URL construction behind reverse proxies."""
        request = MagicMock()

        result = build_absolute_app_url(request, "/import/trakt/private")

        self.assertEqual(result, "https://yamtrack.example.com/import/trakt/private")
        request.build_absolute_uri.assert_not_called()

    @override_settings(URLS=[])
    def test_build_absolute_app_url_falls_back_to_request(self):
        """Test request-based absolute URL construction without URLS."""
        request = MagicMock()
        request.build_absolute_uri.return_value = (
            "http://testserver/import/trakt/private"
        )

        result = build_absolute_app_url(request, "/import/trakt/private")

        self.assertEqual(result, "http://testserver/import/trakt/private")
        request.build_absolute_uri.assert_called_once_with("/import/trakt/private")

    @patch("app.helpers.url_has_allowed_host_and_scheme")
    @patch("app.helpers.HttpResponseRedirect")
    @patch("app.helpers.redirect")
    def test_redirect_back_with_next(self, _, mock_http_redirect, mock_url_check):
        """Test redirect_back with a 'next' parameter."""
        mock_url_check.return_value = True
        mock_http_redirect.return_value = "redirected"

        request = MagicMock()
        request.GET = {"next": "http://example.com/path?page=2&sort=name"}

        result = redirect_back(request)

        # Check that we redirected to the URL without the page parameter
        mock_http_redirect.assert_called_once()
        redirect_url = mock_http_redirect.call_args[0][0]
        self.assertEqual(redirect_url, "http://example.com/path?sort=name")
        self.assertEqual(result, "redirected")

    @patch("app.helpers.url_has_allowed_host_and_scheme")
    @patch("app.helpers.redirect")
    def test_redirect_back_without_next(self, mock_redirect, mock_url_check):
        """Test redirect_back without a 'next' parameter."""
        mock_url_check.return_value = False
        mock_redirect.return_value = "home_redirect"

        request = MagicMock()
        request.GET = {}

        result = redirect_back(request)

        mock_redirect.assert_called_once_with("home")
        self.assertEqual(result, "home_redirect")

    @patch("app.helpers.messages")
    def test_form_error_messages(self, mock_messages):
        """Test form_error_messages function."""
        form = MagicMock()
        form.errors = {
            "title": ["This field is required."],
            "release_date": ["Enter a valid date."],
        }
        request = HttpRequest()

        form_error_messages(form, request)

        # Check that error messages were added
        self.assertEqual(mock_messages.error.call_count, 2)
        mock_messages.error.assert_any_call(request, "Title: This field is required.")
        mock_messages.error.assert_any_call(
            request,
            "Release Date: Enter a valid date.",
        )


class EnrichItemsWithUserDataTest(TestCase):
    """Test the enrich_items_with_user_data function."""

    def setUp(self):
        """Set up test data."""
        self.credentials = {"username": "test", "password": "testpass"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.request = MagicMock()
        self.request.user = self.user

        # Create test items in the database
        self.movie_item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Test Movie",
            image="http://example.com/movie.jpg",
        )

        self.season_item = Item.objects.create(
            media_id="67890",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Test TV Show",
            image="http://example.com/show.jpg",
            season_number=1,
        )

        # Create user tracking data for the movie
        self.movie_media = Movie.objects.create(
            item=self.movie_item,
            user=self.user,
            status=Status.COMPLETED.value,
            progress=1,
        )

    def test_enrich_items_with_user_data(self):
        """Test enriching items with multiple scenarios."""
        raw_items = [
            # Scenario 1: Existing movie with user tracking data
            {
                "media_id": "238",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Test Movie",
                "image": "http://example.com/movie.jpg",
                "release_date": "2023-01-01",
                "rating": 8.5,
                "genre": "Action",
            },
            # Scenario 2: Existing season without user tracking data
            {
                "media_id": "67890",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.SEASON.value,
                "title": "Test TV Show",
                "season_title": "Season 1",
                "season_number": 1,
                "image": "http://example.com/show.jpg",
            },
            # Scenario 3: Non-existent item (raw data only)
            {
                "media_id": "99999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Unknown Movie",
                "image": "http://example.com/unknown.jpg",
                "description": "This movie doesn't exist in our database",
            },
        ]

        enriched_items = enrich_items_with_user_data(self.request, raw_items, "test")
        self.assertEqual(len(enriched_items), 3)

        # Scenario 1: Existing movie with user tracking data
        movie_enriched = enriched_items[0]
        self.assertEqual(movie_enriched["media"], self.movie_media)
        self.assertEqual(movie_enriched["item"]["title"], "Test Movie")
        self.assertEqual(movie_enriched["item"]["media_id"], "238")
        # Verify additional properties are preserved
        self.assertEqual(movie_enriched["item"]["release_date"], "2023-01-01")
        self.assertEqual(movie_enriched["item"]["rating"], 8.5)
        self.assertEqual(movie_enriched["item"]["genre"], "Action")

        # Scenario 2: Existing season without user tracking data
        season_enriched = enriched_items[1]
        self.assertEqual(
            season_enriched["media"],
            None,
        )  # No user tracking for this season
        self.assertEqual(
            season_enriched["item"]["season_title"],
            "Season 1",
        )  # Should use season_title
        self.assertEqual(season_enriched["item"]["season_number"], 1)

        # Scenario 3: Non-existent movie (raw data)
        unknown_movie_enriched = enriched_items[2]
        self.assertEqual(
            unknown_movie_enriched["item"]["media_id"],
            raw_items[2]["media_id"],
        )
        self.assertEqual(unknown_movie_enriched["media"], None)
        self.assertEqual(unknown_movie_enriched["item"]["title"], "Unknown Movie")
        self.assertEqual(unknown_movie_enriched["item"]["media_id"], "99999")
        self.assertEqual(
            unknown_movie_enriched["item"]["description"],
            "This movie doesn't exist in our database",
        )

    def test_hide_completed_recommendations_enabled(self):
        """Test that completed items are hidden when preference is enabled."""
        self.user.hide_completed_recommendations = True
        self.user.save()

        raw_items = [
            {
                "media_id": "238",  # This is our completed movie
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Test Movie",
                "image": "http://example.com/movie.jpg",
            },
            {
                "media_id": "99999",  # Not tracked
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Unknown Movie",
                "image": "http://example.com/unknown.jpg",
            },
        ]

        # When section is "recommendations", completed items should be hidden
        enriched_items = enrich_items_with_user_data(
            self.request, raw_items, "recommendations"
        )
        self.assertEqual(len(enriched_items), 1)
        self.assertEqual(enriched_items[0]["item"]["media_id"], "99999")

    def test_hide_completed_recommendations_disabled(self):
        """Test that completed items are shown when preference is disabled."""
        self.user.hide_completed_recommendations = False
        self.user.save()

        raw_items = [
            {
                "media_id": "238",  # This is our completed movie
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Test Movie",
                "image": "http://example.com/movie.jpg",
            },
            {
                "media_id": "99999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Unknown Movie",
                "image": "http://example.com/unknown.jpg",
            },
        ]

        # With preference disabled, all items should be returned
        enriched_items = enrich_items_with_user_data(
            self.request, raw_items, "recommendations"
        )
        self.assertEqual(len(enriched_items), 2)


class NormalizeTitleTest(TestCase):
    """Test the _normalize_title helper."""

    def test_lowercase(self):
        """Titles are lowercased."""
        self.assertEqual(_normalize_title("The Matrix"), "thematrix")

    def test_strip_punctuation(self):
        """Punctuation and special characters are removed."""
        self.assertEqual(
            _normalize_title("The Witcher 3: Wild Hunt"),
            "thewitcher3wildhunt",
        )

    def test_strip_apostrophes(self):
        """Apostrophes are removed."""
        self.assertEqual(
            _normalize_title("Assassin's Creed"),
            "assassinscreed",
        )

    def test_empty_string(self):
        """Empty input returns empty string."""
        self.assertEqual(_normalize_title(""), "")

    def test_none(self):
        """None input returns empty string."""
        self.assertEqual(_normalize_title(None), "")

    def test_unicode_preserved(self):
        """Non-ASCII alphanumeric characters are preserved."""
        self.assertEqual(_normalize_title("Café"), "café")

    def test_numbers_preserved(self):
        """Digits are preserved."""
        self.assertEqual(_normalize_title("1984"), "1984")


class MarkInLibraryDuplicatesTest(TestCase):
    """Test the mark_in_library_duplicates helper."""

    def setUp(self):
        """Set up test data."""
        self.credentials = {"username": "test", "password": "testpass"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.other_user = get_user_model().objects.create_user(
            username="other", password="testpass"
        )

        # Create items owned by self.user (via Movie media records)
        self.movie_item = Item.objects.create(
            media_id="550",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Fight Club",
            image="http://example.com/fightclub.jpg",
        )
        Movie.objects.create(
            item=self.movie_item,
            user=self.user,
            status=Status.COMPLETED.value,
            progress=1,
        )

        # Create a game item owned by self.user (via Game media record)
        self.game_item = Item.objects.create(
            media_id="1020",
            source=Sources.IGDB.value,
            media_type=MediaTypes.GAME.value,
            title="The Witcher 3: Wild Hunt",
            image="http://example.com/witcher3.jpg",
        )
        Game.objects.create(
            item=self.game_item,
            user=self.user,
            status=Status.IN_PROGRESS.value,
            progress=30,
        )

        # Create an item owned by a DIFFERENT user
        self.other_item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Godfather",
            image="http://example.com/godfather.jpg",
        )
        Movie.objects.create(
            item=self.other_item,
            user=self.other_user,
            status=Status.COMPLETED.value,
            progress=1,
        )

    def test_empty_results(self):
        """Empty results list returns empty list."""
        result = mark_in_library_duplicates(self.user, [])
        self.assertEqual(result, [])

    def test_none_results(self):
        """None results returns None."""
        result = mark_in_library_duplicates(self.user, None)
        self.assertIsNone(result)

    def test_no_user_items(self):
        """When user has no items, all results are marked not in library."""
        new_user = get_user_model().objects.create_user(
            username="empty", password="testpass"
        )
        results = [
            {
                "media_id": "550",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Fight Club",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(new_user, results)
        self.assertFalse(results[0]["in_library"])

    def test_exact_title_match(self):
        """Exact title match marks result as in_library."""
        results = [
            {
                "media_id": "999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Fight Club",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertTrue(results[0]["in_library"])

    def test_case_insensitive_match(self):
        """Title match is case-insensitive."""
        results = [
            {
                "media_id": "999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "FIGHT CLUB",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertTrue(results[0]["in_library"])

    def test_punctuation_insensitive_match(self):
        """Title match ignores punctuation differences."""
        results = [
            {
                "media_id": "999",
                "source": Sources.IGDB.value,
                "media_type": MediaTypes.GAME.value,
                "title": "The Witcher 3 - Wild Hunt",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertTrue(results[0]["in_library"])

    def test_no_match(self):
        """Non-matching title is marked not in_library."""
        results = [
            {
                "media_id": "999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Inception",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertFalse(results[0]["in_library"])

    def test_other_users_items_not_matched(self):
        """Items owned by other users are not considered."""
        results = [
            {
                "media_id": "999",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "The Godfather",
                "image": "http://example.com/img.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertFalse(results[0]["in_library"])

    def test_cross_source_match(self):
        """Same title from different source is detected."""
        # User has "Fight Club" as a TMDB movie.
        # Searching IGDB for a game with the same title should match.
        results = [
            {
                "media_id": "42",
                "source": Sources.IGDB.value,
                "media_type": MediaTypes.GAME.value,
                "title": "Fight Club",
                "image": "http://example.com/fc_game.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertTrue(results[0]["in_library"])

    def test_mixed_results(self):
        """Multiple results are correctly marked."""
        results = [
            {
                "media_id": "1",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Fight Club",
                "image": "http://example.com/1.jpg",
            },
            {
                "media_id": "2",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": "Inception",
                "image": "http://example.com/2.jpg",
            },
            {
                "media_id": "3",
                "source": Sources.IGDB.value,
                "media_type": MediaTypes.GAME.value,
                "title": "the witcher 3 wild hunt",
                "image": "http://example.com/3.jpg",
            },
        ]
        mark_in_library_duplicates(self.user, results)
        self.assertTrue(results[0]["in_library"])
        self.assertFalse(results[1]["in_library"])
        self.assertTrue(results[2]["in_library"])

    def test_single_batch_query(self):
        """Only a fixed number of DB queries regardless of result count."""
        results = [
            {
                "media_id": str(i),
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "title": f"Movie {i}",
                "image": "http://example.com/img.jpg",
            }
            for i in range(20)
        ]

        # Should use exactly 1 query (distinct item titles) regardless of
        # how many results there are.
        with self.assertNumQueries(1):
            mark_in_library_duplicates(self.user, results)
