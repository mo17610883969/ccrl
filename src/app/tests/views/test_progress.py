import datetime
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import (
    TV,
    Anime,
    Episode,
    Item,
    MediaTypes,
    Season,
    Sources,
    Status,
    UserMessage,
    UserMessageLevel,
)


class ProgressEditSeason(TestCase):
    """Test for editing a season progress through views."""

    def setUp(self):
        """Prepare the database with a season and an episode."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        self.item_season = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
        )
        self.season = Season.objects.create(
            item=self.item_season,
            user=self.user,
            status=Status.IN_PROGRESS.value,
        )

        item_ep = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=1,
        )
        episode = Episode(
            item=item_ep,
            related_season=self.season,
            end_date=datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
        )
        Episode.save_base(episode)

    def test_progress_increase(self):
        """Test the increase of progress for a season."""
        self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.SEASON.value,
                    "instance_id": self.season.id,
                },
            ),
            {
                "operation": "increase",
            },
        )

        self.assertEqual(
            Episode.objects.filter(item__media_id="1668").count(),
            2,
        )

        self.assertTrue(
            Episode.objects.filter(
                item__media_id="1668",
                item__episode_number=2,
            ).exists(),
        )

    def test_progress_decrease(self):
        """Test the decrease of progress for a season."""
        self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.SEASON.value,
                    "instance_id": self.season.id,
                },
            ),
            {
                "operation": "decrease",
            },
        )

        self.assertEqual(
            Episode.objects.filter(item__media_id="1668").count(),
            0,
        )


class ProgressEditAnime(TestCase):
    """Test for editing an anime progress through views."""

    def setUp(self):
        """Prepare the database with an anime."""
        self.credentials = {"username": "test", "password": "12345"}
        self.external_credentials = {"username": "test2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.external_user = get_user_model().objects.create_user(
            **self.external_credentials
        )
        self.client.login(**self.credentials)

        self.item = Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Cowboy Bebop",
            image="http://example.com/image.jpg",
        )
        self.anime = Anime.objects.create(
            item=self.item,
            user=self.user,
            status=Status.IN_PROGRESS.value,
            progress=2,
        )

    def test_progress_increase(self):
        """Test the increase of progress for an anime."""
        self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.ANIME.value,
                    "instance_id": self.anime.id,
                },
            ),
            {
                "operation": "increase",
            },
        )

        self.assertEqual(Anime.objects.get(item__media_id="1").progress, 3)

    def test_progress_decrease(self):
        """Test the decrease of progress for an anime."""
        self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.ANIME.value,
                    "instance_id": self.anime.id,
                },
            ),
            {
                "operation": "decrease",
            },
        )

        self.assertEqual(Anime.objects.get(item__media_id="1").progress, 1)

    def test_cannot_edit_another_users_progress(self):
        """Test users cannot edit another user's media progress by instance ID."""
        item = Item.objects.create(
            media_id="2",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Samurai Champloo",
            image="http://example.com/image.jpg",
        )
        anime = Anime(
            item=item,
            user=self.external_user,
            status=Status.IN_PROGRESS.value,
            progress=2,
        )
        Anime.save_base(anime)

        response = self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.ANIME.value,
                    "instance_id": anime.id,
                },
            ),
            {"operation": "increase"},
        )

        self.assertEqual(response.status_code, 404)
        anime.refresh_from_db()
        self.assertEqual(anime.progress, 2)


class ProgressEditPersistentMessages(TestCase):
    """Test HTMX progress edits that create persistent user messages."""

    def setUp(self):
        """Prepare a tracked season that completes on the next episode."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        tv_item = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Friends",
            image="http://example.com/image.jpg",
        )
        self.tv = TV(
            item=tv_item,
            user=self.user,
            status=Status.IN_PROGRESS.value,
        )
        TV.save_base(self.tv)

        season_item = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
        )
        self.season = Season.objects.create(
            item=season_item,
            user=self.user,
            related_tv=self.tv,
            status=Status.IN_PROGRESS.value,
        )

        item_ep = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=1,
        )
        episode = Episode(
            item=item_ep,
            related_season=self.season,
            end_date=datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
        )
        Episode.save_base(episode)

    @patch("app.models.providers.services.get_media_metadata")
    def test_progress_edit_htmx_appends_persistent_messages(
        self,
        mock_get_media_metadata,
    ):
        """HTMX progress edits should append newly created persistent toasts."""
        mock_get_media_metadata.return_value = {
            "episodes": [
                {"episode_number": 1},
                {"episode_number": 2},
            ],
            "season/1": {
                "episodes": [
                    {"episode_number": 1},
                    {"episode_number": 2},
                ],
            },
            "related": {
                "seasons": [{"season_number": 1}],
            },
        }

        response = self.client.post(
            reverse(
                "progress_edit",
                kwargs={
                    "media_type": MediaTypes.SEASON.value,
                    "instance_id": self.season.id,
                },
            ),
            {"operation": "increase"},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="messages-list"')
        self.assertContains(response, 'hx-swap-oob="beforeend"')
        self.assertContains(
            response,
            "Friends S1 was marked as completed automatically.",
        )
        self.assertContains(response, "Friends was marked as completed automatically.")
        self.assertContains(response, reverse("mark_user_messages_shown"))
        self.assertTrue(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message="Friends S1 was marked as completed automatically.",
            ).exists(),
        )
        self.assertTrue(
            UserMessage.objects.filter(
                user=self.user,
                level=UserMessageLevel.SUCCESS,
                message="Friends was marked as completed automatically.",
            ).exists(),
        )


class BulkEpisodeSave(TestCase):
    """Test marking several season episodes as watched at once."""

    def setUp(self):
        """Prepare a tracked season with no watched episodes yet."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        self.item_season = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
        )
        self.season = Season.objects.create(
            item=self.item_season,
            user=self.user,
            status=Status.IN_PROGRESS.value,
        )

        # Mock payload shared by the "season" lookup (get_episode_item) and the
        # "tv_with_seasons" lookup (episode list rebuild / season creation).
        episodes = [
            {"episode_number": 1, "still_path": None},
            {"episode_number": 2, "still_path": None},
            {"episode_number": 3, "still_path": None},
        ]
        self.metadata = {
            "title": "Friends",
            "media_id": "1668",
            "image": "http://example.com/image.jpg",
            "episodes": episodes,
            "season/1": {
                "title": "Season 1",
                "media_id": "1668",
                "season_number": 1,
                "image": "http://example.com/season.jpg",
                "episodes": episodes,
            },
            "season/2": {
                "title": "Season 2",
                "media_id": "1668",
                "season_number": 2,
                "image": "http://example.com/season2.jpg",
                "episodes": episodes,
            },
        }
        self.processed_episodes = [
            {
                "media_id": "1668",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.EPISODE.value,
                "season_number": 1,
                "episode_number": number,
                "title": f"Episode {number}",
                "air_date": "2023-01-01",
                "image": "http://example.com/image.jpg",
                "overview": "",
                "runtime": None,
                "history": [],
            }
            for number in (1, 2, 3)
        ]

    def _post(self, data):
        """Post to the bulk save endpoint as an HTMX request."""
        return self.client.post(
            reverse("episode_bulk_save"),
            data,
            headers={"HX-Request": "true"},
        )

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_marks_multiple_episodes(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """Selecting several episodes watches each one in order."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        response = self._post(
            {
                "media_id": "1668",
                "season_number": 1,
                "source": Sources.TMDB.value,
                "episode_numbers": [1, 2, 3],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Episode.objects.filter(related_season=self.season).count(),
            3,
        )
        for number in (1, 2, 3):
            self.assertTrue(
                Episode.objects.filter(
                    related_season=self.season,
                    item__episode_number=number,
                ).exists(),
            )
        self.assertContains(response, "Marked 3 episodes as watched.")

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_empty_selection_shows_prompt(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """An empty selection records nothing and prompts the user."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        response = self._post(
            {
                "media_id": "1668",
                "season_number": 1,
                "source": Sources.TMDB.value,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Episode.objects.filter(related_season=self.season).count(),
            0,
        )
        self.assertContains(response, "No episodes selected.")

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_already_watched_episode_does_not_error(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """Re-submitting an already watched episode succeeds without errors."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        # Episode 1 has already been watched once.
        self.season.watch(
            1,
            datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
        )

        response = self._post(
            {
                "media_id": "1668",
                "season_number": 1,
                "source": Sources.TMDB.value,
                "episode_numbers": [1, 2],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Episode.objects.filter(
                related_season=self.season,
                item__episode_number=1,
            ).count(),
            2,
        )
        self.assertEqual(
            Episode.objects.filter(
                related_season=self.season,
                item__episode_number=2,
            ).count(),
            1,
        )
        self.assertContains(response, "Marked 2 episodes as watched.")

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_duplicate_numbers_are_deduplicated(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """The same episode number submitted twice is only watched once."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        response = self._post(
            {
                "media_id": "1668",
                "season_number": 1,
                "source": Sources.TMDB.value,
                "episode_numbers": [2, 2],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Episode.objects.filter(
                related_season=self.season,
                item__episode_number=2,
            ).count(),
            1,
        )
        self.assertContains(response, "Marked 1 episode as watched.")

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_failure_rolls_back_all_episodes(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """If any episode fails to save, none of them are recorded."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        real_watch = Season.watch
        state = {"calls": 0}

        def flaky_watch(season_self, episode_number, end_date):
            state["calls"] += 1
            if state["calls"] == 2:
                msg = "boom"
                raise RuntimeError(msg)
            return real_watch(season_self, episode_number, end_date)

        with patch.object(Season, "watch", autospec=True, side_effect=flaky_watch):
            with self.assertRaises(RuntimeError):
                self._post(
                    {
                        "media_id": "1668",
                        "season_number": 1,
                        "source": Sources.TMDB.value,
                        "episode_numbers": [1, 2],
                    },
                )

        self.assertEqual(
            Episode.objects.filter(related_season=self.season).count(),
            0,
        )

    @patch("app.providers.tmdb.process_episodes")
    @patch("app.providers.services.get_media_metadata")
    def test_creates_season_when_missing(
        self,
        mock_get_metadata,
        mock_process_episodes,
    ):
        """Bulk marking creates the season if the user is not tracking it yet."""
        mock_get_metadata.return_value = self.metadata
        mock_process_episodes.return_value = self.processed_episodes

        self.season.delete()
        self.item_season.delete()

        response = self._post(
            {
                "media_id": "1668",
                "season_number": 2,
                "source": Sources.TMDB.value,
                "episode_numbers": [1],
            },
        )

        self.assertEqual(response.status_code, 200)
        new_season = Season.objects.get(
            user=self.user,
            item__media_id="1668",
            item__season_number=2,
        )
        self.assertEqual(
            Episode.objects.filter(related_season=new_season).count(),
            1,
        )
        self.assertContains(response, "Marked 1 episode as watched.")
