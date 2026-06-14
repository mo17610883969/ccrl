from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase

from app.models import (
    Anime,
    Item,
    MediaTypes,
    Sources,
    Status,
)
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


class QuickCompleteTests(TestCase):
    """Test the quick_complete method on the Media model."""

    def setUp(self):
        """Create a user and anime item."""
        self.user = get_user_model().objects.create_user(
            username="test",
            password="12345",
        )
        self.item = Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Cowboy Bebop",
            image="http://example.com/image.jpg",
        )
        self.mock_metadata = {
            "max_progress": 26,
            "details": {
                "end_date": "1999-04-24",
            },
        }

    def _create_anime(self, **kwargs):
        """Helper to create an Anime instance with default values."""
        defaults = {
            "item": self.item,
            "user": self.user,
            "status": Status.PLANNING.value,
        }
        defaults.update(kwargs)
        return Anime.objects.create(**defaults)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_current_date(self, mock_metadata):
        """With CURRENT_DATE pref, end_date should be set to now."""
        mock_metadata.return_value = self.mock_metadata
        self.user.quick_watch_date = QuickWatchDateChoices.CURRENT_DATE
        self.user.save()

        anime = self._create_anime()
        anime.quick_complete()

        anime.refresh_from_db()
        self.assertEqual(anime.status, Status.COMPLETED.value)
        self.assertEqual(anime.progress, 26)
        self.assertIsNotNone(anime.end_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_release_date(self, mock_metadata):
        """With RELEASE_DATE pref, end_date should come from metadata."""
        mock_metadata.return_value = self.mock_metadata
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        anime = self._create_anime()
        anime.quick_complete()

        anime.refresh_from_db()
        self.assertEqual(anime.status, Status.COMPLETED.value)
        self.assertIsNotNone(anime.end_date)
        self.assertEqual(anime.end_date.year, 1999)
        self.assertEqual(anime.end_date.month, 4)
        self.assertEqual(anime.end_date.day, 24)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_no_date(self, mock_metadata):
        """With NO_DATE pref, end_date should remain None."""
        mock_metadata.return_value = self.mock_metadata
        self.user.quick_watch_date = QuickWatchDateChoices.NO_DATE
        self.user.save()

        anime = self._create_anime()
        anime.quick_complete()

        anime.refresh_from_db()
        self.assertEqual(anime.status, Status.COMPLETED.value)
        self.assertIsNone(anime.end_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_preserves_existing_end_date(self, mock_metadata):
        """If user already set end_date, quick_complete must not overwrite it."""
        mock_metadata.return_value = self.mock_metadata
        self.user.quick_watch_date = QuickWatchDateChoices.CURRENT_DATE
        self.user.save()

        existing_date = datetime(2023, 6, 15, 12, 0, tzinfo=ZoneInfo("UTC"))
        anime = self._create_anime(end_date=existing_date)
        anime.quick_complete()

        anime.refresh_from_db()
        self.assertEqual(anime.status, Status.COMPLETED.value)
        self.assertEqual(anime.end_date, existing_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_release_date_missing(self, mock_metadata):
        """When metadata has no date, RELEASE_DATE pref leaves end_date None."""
        mock_metadata.return_value = {
            "max_progress": 26,
            "details": {},
        }
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        anime = self._create_anime()
        anime.quick_complete()

        anime.refresh_from_db()
        self.assertEqual(anime.status, Status.COMPLETED.value)
        self.assertIsNone(anime.end_date)

    @patch("app.models.providers.services.get_media_metadata")
    def test_quick_complete_no_date_key_media_type(self, mock_metadata):
        """Media types without date_key (e.g. comic) should not crash."""
        mock_metadata.return_value = {
            "max_progress": 10,
            "details": {},
        }
        self.user.quick_watch_date = QuickWatchDateChoices.RELEASE_DATE
        self.user.save()

        comic_item = Item.objects.create(
            media_id="999",
            source=Sources.COMICVINE.value,
            media_type=MediaTypes.COMIC.value,
            title="Test Comic",
            image="http://example.com/comic.jpg",
        )
        from app.models import Comic

        comic = Comic.objects.create(
            item=comic_item,
            user=self.user,
            status=Status.PLANNING.value,
        )
        comic.quick_complete()

        comic.refresh_from_db()
        self.assertEqual(comic.status, Status.COMPLETED.value)
        self.assertEqual(comic.progress, 10)
        # No date_key for comic, so release_date is None -> end_date stays None
        self.assertIsNone(comic.end_date)
        # get_media_metadata is only called by process_status (for max_progress),
        # NOT by quick_complete for date lookup (comic has no date_key)
        self.assertEqual(mock_metadata.call_count, 1)
