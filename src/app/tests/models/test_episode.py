from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from app.models import (
    TV,
    Episode,
    Item,
    MediaTypes,
    Season,
    Sources,
    Status,
    UserMessage,
    UserMessageLevel,
)

mock_path = Path(__file__).resolve().parent.parent / "mock_data"


class EpisodeModel(TestCase):
    """Test the custom save of the Episode model."""

    def setUp(self):
        """Create a user and a season."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)

        item_season = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
        )

        self.season = Season.objects.create(
            item=item_season,
            user=self.user,
            status=Status.IN_PROGRESS.value,
            notes="",
        )

    def test_episode_save(self):
        """Test the custom save method of the Episode model."""
        for i in range(1, 25):
            item_episode = Item.objects.create(
                media_id="1668",
                source=Sources.TMDB.value,
                media_type=MediaTypes.EPISODE.value,
                title="Friends",
                image="http://example.com/image.jpg",
                season_number=1,
                episode_number=i,
            )
            Episode.objects.create(
                item=item_episode,
                related_season=self.season,
                end_date=datetime(2023, 6, i, 0, 0, tzinfo=UTC),
            )

        self.assertEqual(self.season.status, Status.COMPLETED.value)

    def test_episode_save_no_external_api_call(self):
        """Test that Episode.save does not call external API for max_progress."""
        # Create all 3 episode items in DB
        for i in range(1, 4):
            Item.objects.create(
                media_id="1668",
                source=Sources.TMDB.value,
                media_type=MediaTypes.EPISODE.value,
                title="Friends",
                image="http://example.com/image.jpg",
                season_number=1,
                episode_number=i,
            )

        # Watch episode 1 - should NOT be finale (DB has 3 episodes)
        item_ep1 = Item.objects.get(
            media_id="1668",
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=1,
        )
        with patch("app.models.providers.services.get_media_metadata") as mock_api:
            Episode.objects.create(
                item=item_ep1,
                related_season=self.season,
                end_date=datetime(2023, 6, 1, 0, 0, tzinfo=UTC),
            )
            # Verify no external API was called during Episode.save
            mock_api.assert_not_called()

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        # Watch episode 2 - still not finale
        item_ep2 = Item.objects.get(
            media_id="1668",
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=2,
        )
        Episode.objects.create(
            item=item_ep2,
            related_season=self.season,
            end_date=datetime(2023, 6, 2, 0, 0, tzinfo=UTC),
        )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        # Watch episode 3 (finale) - should complete the season
        item_ep3 = Item.objects.get(
            media_id="1668",
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=3,
        )
        # Mock only for _start_next_available_season which is called after completion
        with patch("app.models.providers.services.get_media_metadata") as mock_api:
            mock_api.return_value = {
                "related": {"seasons": [{"season_number": 1}]},
            }
            Episode.objects.create(
                item=item_ep3,
                related_season=self.season,
                end_date=datetime(2023, 6, 3, 0, 0, tzinfo=UTC),
            )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)

    def test_episode_delete_updates_max_progress(self):
        """Test that deleting an episode correctly updates max_progress from DB."""
        # Create 3 episode items
        items = []
        for i in range(1, 4):
            item = Item.objects.create(
                media_id="1668",
                source=Sources.TMDB.value,
                media_type=MediaTypes.EPISODE.value,
                title="Friends",
                image="http://example.com/image.jpg",
                season_number=1,
                episode_number=i,
            )
            items.append(item)

        # Create episodes for all 3
        episodes = []
        for i, item in enumerate(items):
            ep = Episode.objects.create(
                item=item,
                related_season=self.season,
                end_date=datetime(2023, 6, i + 1, 0, 0, tzinfo=UTC),
            )
            episodes.append(ep)

        # After watching all 3, season should be completed
        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)

        # Delete the last episode (ep 3)
        # Mock for _start_next_available_season called via _handle_completed_season
        with patch("app.models.providers.services.get_media_metadata") as mock_api:
            mock_api.return_value = {
                "related": {"seasons": [{"season_number": 1}]},
            }
            episodes[2].delete()

        # Season should now be in progress since we deleted the finale
        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        # Now re-add the episode - season should complete again
        with patch("app.models.providers.services.get_media_metadata") as mock_api:
            mock_api.return_value = {
                "related": {"seasons": [{"season_number": 1}]},
            }
            Episode.objects.create(
                item=items[2],
                related_season=self.season,
                end_date=datetime(2023, 6, 4, 0, 0, tzinfo=UTC),
            )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)


class EpisodeStatusTests(TestCase):
    """Test how Episode model affects Season and TV statuses."""

    def setUp(self):
        """Create test data."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)

        self.tv_item = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Test Show",
            image="http://example.com/image.jpg",
        )

        self.tv = TV.objects.create(
            item=self.tv_item,
            user=self.user,
            status=Status.PLANNING.value,
        )

        self.season_item = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Test Show",
            image="http://example.com/image.jpg",
            season_number=1,
        )

        self.season = Season.objects.create(
            item=self.season_item,
            user=self.user,
            related_tv=self.tv,
            status=Status.PLANNING.value,
        )

        self.episode_item = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=1,
        )

    def test_first_episode_sets_season_in_progress(self):
        """Test first episode sets season to IN_PROGRESS."""
        # Pre-create episode 2 item in DB so max_progress = 2
        Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 2",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=2,
        )

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        self.tv.refresh_from_db()
        self.assertEqual(self.tv.status, Status.IN_PROGRESS.value)

    @patch("app.models.providers.services.get_media_metadata")
    def test_last_episode_sets_season_completed(self, mock_get_metadata):
        """Test last episode sets season to COMPLETED."""
        # Only 1 episode in DB (episode 1), so max_progress = 1 -> is_finale = True
        # Mock is needed for _handle_completed_season -> _start_next_available_season
        mock_get_metadata.return_value = {
            "related": {
                "seasons": [{"season_number": 1}],
            },
        }

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)

        self.tv.refresh_from_db()
        self.assertEqual(self.tv.status, Status.COMPLETED.value)

    def test_middle_episode_does_not_change_status(self):
        """Test middle episode doesn't change season/TV status."""
        # Pre-create all 3 episode items in DB so max_progress = 3
        Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 2",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=2,
        )
        Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 3",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=3,
        )

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        ep_item2 = Item.objects.get(
            media_id="123",
            media_type=MediaTypes.EPISODE.value,
            season_number=1,
            episode_number=2,
        )

        with patch("app.models.bulk_update_with_history") as mock_bulk_update:
            Episode.objects.create(
                item=ep_item2,
                related_season=self.season,
                end_date=timezone.now(),
            )

            mock_bulk_update.assert_not_called()

    @patch("app.models.providers.services.get_media_metadata")
    def test_last_season_completes_tv_show(self, mock_get_metadata):
        """Test last season completion also completes TV show."""
        # Only 1 episode in DB -> is_finale = True
        # Mock needed for _handle_completed_season -> _start_next_available_season
        mock_get_metadata.return_value = {
            "related": {
                "seasons": [{"season_number": 1}],
            },
        }

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        self.tv.refresh_from_db()
        self.assertEqual(self.tv.status, Status.COMPLETED.value)
        self.assertTrue(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message=f"{self.tv} was marked as completed automatically.",
            ).exists(),
        )

    @patch("app.models.providers.services.get_media_metadata")
    def test_non_last_season_starts_next_season(self, mock_get_metadata):
        """Test non-last season completion starts the next season."""
        next_season_item = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Test Show",
            image="http://example.com/image2.jpg",
            season_number=2,
        )
        next_season = Season.objects.create(
            item=next_season_item,
            user=self.user,
            related_tv=self.tv,
            status=Status.PLANNING.value,
        )

        # Only 1 episode in DB for season 1 -> is_finale = True
        # Mock needed for _start_next_available_season
        mock_get_metadata.return_value = {
            "related": {
                "seasons": [
                    {
                        "season_number": 1,
                        "first_air_date": datetime(2020, 1, 1, tzinfo=UTC),
                    },
                    {
                        "season_number": 2,
                        "first_air_date": datetime(2020, 1, 1, tzinfo=UTC),
                    },
                ],
            },
        }

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        next_season.refresh_from_db()
        self.assertEqual(next_season.status, Status.IN_PROGRESS.value)

        self.tv.refresh_from_db()
        self.assertEqual(self.tv.status, Status.IN_PROGRESS.value)
        self.assertTrue(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message=f"{self.season} was marked as completed automatically.",
            ).exists(),
        )
        self.assertTrue(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.INFO,
                message=f"{self.tv} Season 2 was marked as in progress automatically.",
            ).exists(),
        )

    @patch("app.models.providers.services.get_media_metadata")
    def test_non_last_season_with_future_next_season_keeps_planning(
        self,
        mock_get_metadata,
    ):
        """Future seasons should not auto-start when the current one completes."""
        next_season_item = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Test Show",
            image="http://example.com/image2.jpg",
            season_number=2,
        )
        next_season = Season.objects.create(
            item=next_season_item,
            user=self.user,
            related_tv=self.tv,
            status=Status.PLANNING.value,
        )

        # Only 1 episode in DB for season 1 -> is_finale = True
        # Mock needed for _start_next_available_season (checks future air dates)
        mock_get_metadata.return_value = {
            "related": {
                "seasons": [
                    {
                        "season_number": 1,
                        "first_air_date": datetime(2020, 1, 1, tzinfo=UTC),
                    },
                    {
                        "season_number": 2,
                        "first_air_date": datetime(2999, 1, 1, tzinfo=UTC),
                    },
                ],
            },
        }

        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=timezone.now(),
        )

        next_season.refresh_from_db()
        self.tv.refresh_from_db()

        self.assertEqual(next_season.status, Status.PLANNING.value)
        self.assertEqual(self.tv.status, Status.IN_PROGRESS.value)

    @patch("app.models.providers.services.get_media_metadata")
    def test_rewatch_last_episode_does_not_duplicate_completion_messages(
        self,
        mock_get_metadata,
    ):
        """Rewatching a finale should not create duplicate completion toasts."""
        # Only 1 episode in DB -> is_finale = True for both watches
        # Mock needed for _start_next_available_season
        mock_get_metadata.return_value = {
            "related": {
                "seasons": [{"season_number": 1}],
            },
        }

        first_watch_time = timezone.now()
        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=first_watch_time,
        )
        second_watch_time = first_watch_time + timedelta(days=1)
        Episode.objects.create(
            item=self.episode_item,
            related_season=self.season,
            end_date=second_watch_time,
        )

        self.season.refresh_from_db()
        self.tv.refresh_from_db()

        self.assertEqual(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message=f"{self.season} was marked as completed automatically.",
            ).count(),
            1,
        )
        self.assertEqual(self.season.status, Status.COMPLETED.value)
        self.assertEqual(self.tv.status, Status.COMPLETED.value)
        self.assertEqual(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message=f"{self.tv} was marked as completed automatically.",
            ).count(),
            1,
        )
