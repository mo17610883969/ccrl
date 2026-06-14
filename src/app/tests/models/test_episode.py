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
        """A non-final episode moves the season to IN_PROGRESS without TMDB."""
        # The season already tracks a second episode locally, so episode 1 is
        # not the finale. max_progress is derived from these local rows, so the
        # metadata provider must never be queried for a non-final episode.
        ep_item2 = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 2",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=2,
        )
        Episode.save_base(
            Episode(
                item=ep_item2,
                related_season=self.season,
                end_date=timezone.now(),
            ),
        )

        with patch("app.models.providers.services.get_media_metadata") as mock_meta:
            Episode.objects.create(
                item=self.episode_item,
                related_season=self.season,
                end_date=timezone.now(),
            )
            mock_meta.assert_not_called()

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        self.tv.refresh_from_db()
        self.assertEqual(self.tv.status, Status.IN_PROGRESS.value)

    @patch("app.models.providers.services.get_media_metadata")
    def test_last_episode_sets_season_completed(self, mock_get_metadata):
        """Test last episode sets season to COMPLETED."""
        mock_metadata = {
            "season/1": {
                "episodes": [{"episode_number": 1}],
            },
            "related": {
                "seasons": [{"season_number": 1}],
            },
        }
        mock_get_metadata.return_value = mock_metadata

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
        """A genuine middle episode leaves already-in-progress statuses alone."""
        # Season tracks four episodes locally (max_progress == 4), so episode 2
        # is a middle episode rather than the finale.
        for episode_number in (1, 3, 4):
            item = Item.objects.create(
                media_id="123",
                source=Sources.TMDB.value,
                media_type=MediaTypes.EPISODE.value,
                title=f"Test Episode {episode_number}",
                image="http://example.com/image.jpg",
                season_number=1,
                episode_number=episode_number,
            )
            Episode.save_base(
                Episode(
                    item=item,
                    related_season=self.season,
                    end_date=timezone.now(),
                ),
            )

        # Both parents are already IN_PROGRESS, so a middle episode must not
        # write any status updates.
        self.season.status = Status.IN_PROGRESS.value
        Season.save_base(self.season)
        self.tv.status = Status.IN_PROGRESS.value
        TV.save_base(self.tv)

        ep_item2 = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 2",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=2,
        )

        with patch("app.models.providers.services.get_media_metadata") as mock_meta:
            with patch("app.models.bulk_update_with_history") as mock_bulk_update:
                Episode.objects.create(
                    item=ep_item2,
                    related_season=self.season,
                    end_date=timezone.now(),
                )

                mock_bulk_update.assert_not_called()
                mock_meta.assert_not_called()

    @patch("app.models.providers.services.get_media_metadata")
    def test_last_season_completes_tv_show(self, mock_get_metadata):
        """Test last season completion also completes TV show."""
        mock_metadata = {
            "season/1": {
                "episodes": [{"episode_number": 1}],
            },
            "related": {
                "seasons": [{"season_number": 1}],  # Only one season
            },
        }
        mock_get_metadata.return_value = mock_metadata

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

        mock_metadata = {
            "season/1": {
                "episodes": [{"episode_number": 1}],
            },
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
        mock_get_metadata.return_value = mock_metadata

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

        mock_get_metadata.return_value = {
            "season/1": {
                "episodes": [{"episode_number": 1}],
            },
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
        mock_get_metadata.return_value = {
            "season/1": {
                "episodes": [{"episode_number": 1}],
            },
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

    def test_max_progress_uses_distinct_local_episode_numbers(self):
        """Duplicate episode rows count once toward the local season length."""
        # Two Episode rows reference the same episode item (a rewatch), so the
        # raw row count is 2 while the distinct episode_number count is 1.
        for _ in range(2):
            Episode.save_base(
                Episode(
                    item=self.episode_item,
                    related_season=self.season,
                    end_date=timezone.now(),
                ),
            )

        self.assertEqual(self.season.episodes.count(), 2)
        self.assertEqual(
            self.season.episodes.values("item__episode_number").distinct().count(),
            1,
        )

        # Because the season resolves to a single distinct episode, marking
        # episode 1 is recognised as the finale.
        with patch("app.models.providers.services.get_media_metadata") as mock_meta:
            mock_meta.return_value = {
                "season/1": {"episodes": [{"episode_number": 1}]},
                "related": {"seasons": [{"season_number": 1}]},
            }
            Episode.objects.create(
                item=self.episode_item,
                related_season=self.season,
                end_date=timezone.now(),
            )

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)

    def test_max_progress_recomputes_after_episode_deletion(self):
        """Deleting an episode lowers the locally derived season length."""
        ep_item2 = Item.objects.create(
            media_id="123",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Test Episode 2",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=2,
        )
        episode_two = Episode(
            item=ep_item2,
            related_season=self.season,
            end_date=timezone.now(),
        )
        Episode.save_base(episode_two)

        # With two episodes present, marking episode 1 is not the finale and
        # never touches the metadata provider.
        with patch("app.models.providers.services.get_media_metadata") as mock_meta:
            Episode.objects.create(
                item=self.episode_item,
                related_season=self.season,
                end_date=timezone.now(),
            )
            mock_meta.assert_not_called()

        self.season.refresh_from_db()
        self.assertEqual(self.season.status, Status.IN_PROGRESS.value)

        # Deleting episode 2 leaves a single episode tracked locally.
        episode_two.delete()
        self.assertEqual(
            self.season.episodes.values("item__episode_number").distinct().count(),
            1,
        )

        # Re-marking episode 1 now resolves it as the finale.
        with patch("app.models.providers.services.get_media_metadata") as mock_meta:
            mock_meta.return_value = {
                "season/1": {"episodes": [{"episode_number": 1}]},
                "related": {"seasons": [{"season_number": 1}]},
            }
            Episode.objects.create(
                item=self.episode_item,
                related_season=self.season,
                end_date=timezone.now(),
            )

        self.season.refresh_from_db()
        self.tv.refresh_from_db()
        self.assertEqual(self.season.status, Status.COMPLETED.value)
        self.assertEqual(self.tv.status, Status.COMPLETED.value)
