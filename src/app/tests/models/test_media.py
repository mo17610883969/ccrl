from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from app.models import (
    Anime,
    Comic,
    Item,
    MediaTypes,
    Sources,
    Status,
)
from events.calendar.helpers import date_parser
from users.models import QuickWatchDateChoices

mock_path = Path(__file__).resolve().parent.parent / "mock_data"


class MediaModel(TestCase):
    """Test the custom save of the Media model."""

    def setUp(self):
        """Create a user."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)

        item_anime = Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Cowboy Bebop",
            image="http://example.com/image.jpg",
        )

        self.anime = Anime.objects.create(
            item=item_anime,
            user=self.user,
            status=Status.PLANNING.value,
        )

    def test_completed_progress(self):
        """When completed, the progress should be the total number of episodes."""
        self.anime.status = Status.COMPLETED.value
        self.anime.save()
        self.assertEqual(
            Anime.objects.get(item__media_id="1", user=self.user).progress,
            26,
        )

    def test_progress_is_max(self):
        """When progress is maximum number of episodes.

        Status should be completed and end_date the current date if not specified.
        """
        self.anime.status = Status.IN_PROGRESS.value
        self.anime.progress = 26
        self.anime.save()

        self.assertEqual(
            Anime.objects.get(item__media_id="1", user=self.user).status,
            Status.COMPLETED.value,
        )
        self.assertIsNotNone(
            Anime.objects.get(item__media_id="1", user=self.user).end_date,
        )

    def test_progress_bigger_than_max(self):
        """When progress is bigger than max, it should be set to max."""
        self.anime.status = Status.IN_PROGRESS.value
        self.anime.progress = 30
        self.anime.save()
        self.assertEqual(
            Anime.objects.get(item__media_id="1", user=self.user).progress,
            26,
        )


class MediaQuickCompleteTests(TestCase):
    """Tests for Media.quick_complete and Media.get_release_date."""

    def setUp(self):
        """Create a user and an anime in planning status."""
        self.credentials = {"username": "quick", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)

        item_anime = Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Cowboy Bebop",
            image="http://example.com/image.jpg",
        )
        self.anime = Anime.objects.create(
            item=item_anime,
            user=self.user,
            status=Status.PLANNING.value,
        )

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_current_date(self, mock_metadata):
        """CURRENT_DATE preference sets end_date to today."""
        mock_metadata.return_value = {"max_progress": 26, "details": {}}
        self.user.quick_watch_date = QuickWatchDateChoices.CURRENT_DATE
        self.user.save()

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertIsNotNone(self.anime.end_date)
        self.assertEqual(self.anime.end_date.date(), timezone.now().date())

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_no_date(self, mock_metadata):
        """NO_DATE preference leaves end_date unset."""
        mock_metadata.return_value = {"max_progress": 26, "details": {}}
        self.user.quick_watch_date = QuickWatchDateChoices.NO_DATE
        self.user.save()

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertIsNone(self.anime.end_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_release_date(self, mock_metadata):
        """RELEASE_DATE preference sets end_date from provider metadata."""
        mock_metadata.return_value = {
            "max_progress": 26,
            "details": {"end_date": "1998-04-03"},
        }
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertEqual(self.anime.end_date, date_parser("1998-04-03"))

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_release_date_missing(self, mock_metadata):
        """RELEASE_DATE preference with no available date leaves end_date unset."""
        mock_metadata.return_value = {"max_progress": 26, "details": {}}
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertIsNone(self.anime.end_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_preserves_manual_end_date(self, mock_metadata):
        """A manually set end_date is preserved and not overwritten."""
        mock_metadata.return_value = {
            "max_progress": 26,
            "details": {"end_date": "1998-04-03"},
        }
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        manual_date = datetime(2000, 1, 1, tzinfo=UTC)
        self.anime.end_date = manual_date

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertEqual(self.anime.end_date, manual_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_default_preference_uses_current_date(self, mock_metadata):
        """The default preference (CURRENT_DATE) sets end_date to today."""
        mock_metadata.return_value = {"max_progress": 26, "details": {}}

        self.anime.quick_complete()

        self.anime.refresh_from_db()
        self.assertEqual(self.anime.status, Status.COMPLETED.value)
        self.assertIsNotNone(self.anime.end_date)
        self.assertEqual(self.anime.end_date.date(), timezone.now().date())

    @patch("app.models.providers.services.get_media_metadata")
    def test_get_release_date_parses_metadata(self, mock_metadata):
        """get_release_date parses the date_key field from metadata."""
        mock_metadata.return_value = {
            "max_progress": 26,
            "details": {"end_date": "1998-04-03"},
        }
        self.assertEqual(self.anime.get_release_date(), date_parser("1998-04-03"))

    @patch("app.models.providers.services.get_media_metadata")
    def test_get_release_date_invalid_returns_none(self, mock_metadata):
        """get_release_date returns None when the date cannot be parsed."""
        mock_metadata.return_value = {
            "max_progress": 26,
            "details": {"end_date": "not-a-date"},
        }
        self.assertIsNone(self.anime.get_release_date())

    def test_get_release_date_no_date_key_returns_none(self):
        """get_release_date returns None for media types without a date_key."""
        comic_item = Item.objects.create(
            media_id="2",
            source=Sources.COMICVINE.value,
            media_type=MediaTypes.COMIC.value,
            title="Batman",
            image="http://example.com/image.jpg",
        )
        comic = Comic.objects.create(
            item=comic_item,
            user=self.user,
            status=Status.PLANNING.value,
        )
        self.assertIsNone(comic.get_release_date())
