import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from app.models import (
    TV,
    Anime,
    Episode,
    Item,
    MediaTypes,
    Movie,
    Season,
    Sources,
    Status,
)


class CreateMedia(TestCase):
    """Test the creation of media objects through views."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.external_credentials = {"username": "test2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.external_user = get_user_model().objects.create_user(
            **self.external_credentials
        )
        self.client.login(**self.credentials)

    @override_settings(MEDIA_ROOT=("create_media"))
    def test_create_anime(self):
        """Test the creation of a TV object."""
        Item.objects.create(
            media_id="1",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Test Anime",
            image="http://example.com/image.jpg",
        )
        self.client.post(
            reverse("media_save"),
            {
                "media_id": "1",
                "source": Sources.MAL.value,
                "media_type": MediaTypes.ANIME.value,
                "status": Status.PLANNING.value,
                "progress": 0,
                "repeats": 0,
            },
        )
        self.assertEqual(
            Anime.objects.filter(item__media_id="1", user=self.user).exists(),
            True,
        )

    @override_settings(MEDIA_ROOT=("create_media"))
    def test_create_tv(self):
        """Test the creation of a TV object through views."""
        Item.objects.create(
            media_id="5895",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Friends",
            image="http://example.com/image.jpg",
        )
        self.client.post(
            reverse("media_save"),
            {
                "media_id": "5895",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.TV.value,
                "status": Status.PLANNING.value,
            },
        )
        self.assertEqual(
            TV.objects.filter(item__media_id="5895", user=self.user).exists(),
            True,
        )

    def test_create_season(self):
        """Test the creation of a Season through views."""
        Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.SEASON.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
        )
        self.client.post(
            reverse("media_save"),
            {
                "media_id": "1668",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.SEASON.value,
                "season_number": 1,
                "status": Status.PLANNING.value,
            },
        )
        self.assertEqual(
            Season.objects.filter(item__media_id="1668", user=self.user).exists(),
            True,
        )

    def test_create_episodes(self):
        """Test the creation of Episode through views."""
        self.client.post(
            reverse("episode_save"),
            {
                "media_id": "1668",
                "season_number": 1,
                "episode_number": 1,
                "source": Sources.TMDB.value,
                "date": "2023-06-01T00:00",
            },
        )
        self.assertEqual(
            Episode.objects.filter(
                item__media_id="1668",
                related_season__user=self.user,
                item__episode_number=1,
            ).exists(),
            True,
        )


class EditMedia(TestCase):
    """Test the editing of media objects through views."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.external_credentials = {"username": "test2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.external_user = get_user_model().objects.create_user(
            **self.external_credentials
        )
        self.client.login(**self.credentials)

    def test_edit_movie_score(self):
        """Test the editing of a movie score."""
        item = Item.objects.create(
            media_id="10494",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Perfect Blue",
            image="http://example.com/image.jpg",
        )
        movie = Movie.objects.create(
            item=item,
            user=self.user,
            score=9,
            progress=1,
            status=Status.COMPLETED.value,
            notes="Nice",
            start_date=datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
            end_date=datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
        )

        self.client.post(
            reverse("media_save"),
            {
                "instance_id": movie.id,
                "media_id": "10494",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "score": 10,
                "progress": 1,
                "status": Status.COMPLETED.value,
                "notes": "Nice",
            },
        )
        self.assertEqual(Movie.objects.get(item__media_id="10494").score, 10)

    def test_cannot_edit_another_users_media(self):
        """Test users cannot edit another user's media by instance ID."""
        item = Item.objects.create(
            media_id="10494",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Perfect Blue",
            image="http://example.com/image.jpg",
        )
        movie = Movie.objects.create(
            item=item,
            user=self.external_user,
            score=9,
            progress=0,
            status=Status.PLANNING.value,
            notes="Nice",
        )

        response = self.client.post(
            reverse("media_save"),
            {
                "instance_id": movie.id,
                "media_id": "10494",
                "source": Sources.TMDB.value,
                "media_type": MediaTypes.MOVIE.value,
                "score": 10,
                "progress": 0,
                "status": Status.PLANNING.value,
                "notes": "Changed",
            },
        )

        self.assertEqual(response.status_code, 404)
        movie.refresh_from_db()
        self.assertEqual(movie.score, 9)
        self.assertEqual(movie.notes, "Nice")

    def test_cannot_update_another_users_media_score(self):
        """Test users cannot update another user's score by instance ID."""
        item = Item.objects.create(
            media_id="10494",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Perfect Blue",
            image="http://example.com/image.jpg",
        )
        movie = Movie.objects.create(
            item=item,
            user=self.external_user,
            score=9,
            progress=0,
            status=Status.PLANNING.value,
        )

        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": movie.id,
                },
            ),
            {"score": 10},
        )

        self.assertEqual(response.status_code, 404)
        movie.refresh_from_db()
        self.assertEqual(movie.score, 9)


class DeleteMedia(TestCase):
    """Test the deletion of media objects through views."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.external_credentials = {"username": "test2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.external_user = get_user_model().objects.create_user(
            **self.external_credentials
        )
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

        self.item_ep = Item.objects.create(
            media_id="1668",
            source=Sources.TMDB.value,
            media_type=MediaTypes.EPISODE.value,
            title="Friends",
            image="http://example.com/image.jpg",
            season_number=1,
            episode_number=1,
        )
        self.episode = Episode.objects.create(
            item=self.item_ep,
            related_season=self.season,
            end_date=datetime.datetime(2023, 6, 1, 0, 0, tzinfo=datetime.UTC),
        )

    def test_delete_tv(self):
        """Test the deletion of a tv through views."""
        self.assertEqual(TV.objects.filter(user=self.user).count(), 1)
        tv_obj = TV.objects.get(user=self.user)

        self.client.post(
            reverse("media_delete"),
            data={
                "instance_id": tv_obj.id,
                "media_type": MediaTypes.TV.value,
            },
        )

        self.assertEqual(Movie.objects.filter(user=self.user).count(), 0)

    def test_delete_season(self):
        """Test the deletion of a season through views."""
        self.client.post(
            reverse(
                "media_delete",
            ),
            data={"instance_id": self.season.id, "media_type": MediaTypes.SEASON.value},
        )

        self.assertEqual(Season.objects.filter(user=self.user).count(), 0)
        self.assertEqual(
            Episode.objects.filter(related_season__user=self.user).count(),
            0,
        )

    def test_cannot_delete_another_users_media(self):
        """Test users cannot delete another user's media by instance ID."""
        item = Item.objects.create(
            media_id="10494",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Perfect Blue",
            image="http://example.com/image.jpg",
        )
        movie = Movie.objects.create(
            item=item,
            user=self.external_user,
            progress=0,
            status=Status.PLANNING.value,
        )

        response = self.client.post(
            reverse("media_delete"),
            data={
                "instance_id": movie.id,
                "media_type": MediaTypes.MOVIE.value,
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Movie.objects.filter(id=movie.id).exists())

    def test_unwatch_episode(self):
        """Test unwatching of an episode through views."""
        self.client.post(
            reverse("media_delete"),
            data={
                "instance_id": self.episode.id,
                "media_type": MediaTypes.EPISODE.value,
            },
        )

        self.assertEqual(
            Episode.objects.filter(related_season__user=self.user).count(),
            0,
        )


class InlineScoreEdit(TestCase):
    """Test inline score editing from the media list (grid + table views)."""

    def setUp(self):
        """Create a user with a few rated movies and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.external_credentials = {"username": "test2", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.external_user = get_user_model().objects.create_user(
            **self.external_credentials,
        )
        self.client.login(**self.credentials)

        self.low_item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Low Score Movie",
            image="http://example.com/image.jpg",
        )
        self.low_movie = Movie.objects.create(
            item=self.low_item,
            user=self.user,
            status=Status.COMPLETED.value,
            score=3,
        )

        self.high_item = Item.objects.create(
            media_id="238",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="High Score Movie",
            image="http://example.com/image.jpg",
        )
        self.high_movie = Movie.objects.create(
            item=self.high_item,
            user=self.user,
            status=Status.COMPLETED.value,
            score=9,
        )

        self.unrated_item = Item.objects.create(
            media_id="424",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Unrated Movie",
            image="http://example.com/image.jpg",
        )
        self.unrated_movie = Movie.objects.create(
            item=self.unrated_item,
            user=self.user,
            status=Status.PLANNING.value,
            score=None,
        )

        self.list_url = reverse(
            "medialist",
            args=[self.user.username, MediaTypes.MOVIE.value],
        )
        self.score_url = reverse(
            "update_media_score",
            kwargs={
                "media_type": MediaTypes.MOVIE.value,
                "instance_id": self.low_movie.id,
            },
        )

    def test_grid_list_renders_score_editor(self):
        """The grid view renders the inline rating picker for the owner."""
        response = self.client.get(self.list_url + "?layout=grid")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app/components/score_editor.html")
        self.assertContains(response, "Select a rating")
        self.assertContains(response, self.score_url)

    def test_table_list_renders_score_editor(self):
        """The table view renders the inline rating picker for the owner."""
        response = self.client.get(self.list_url + "?layout=table")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app/components/score_editor.html")
        self.assertContains(response, "Select a rating")
        self.assertContains(response, self.score_url)

    def test_unrated_item_shows_rate_affordance(self):
        """Items without a score still get a clickable 'Rate' affordance."""
        response = self.client.get(self.list_url + "?layout=grid")

        self.assertContains(response, "Rate")

    def test_other_users_public_list_has_no_editor(self):
        """Viewing another user's (public) list shows no inline editor."""
        self.external_user.profile_private = False
        self.external_user.save(update_fields=["profile_private"])
        ext_item = Item.objects.create(
            media_id="680",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Their Movie",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=ext_item,
            user=self.external_user,
            status=Status.COMPLETED.value,
            score=5,
        )

        response = self.client.get(
            reverse(
                "medialist",
                args=[self.external_user.username, MediaTypes.MOVIE.value],
            )
            + "?layout=grid",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateNotUsed(response, "app/components/score_editor.html")
        self.assertNotContains(response, "Select a rating")

    def test_inline_update_returns_partial_in_place(self):
        """An inline edit not sorted by score swaps the widget back in place."""
        response = self.client.post(
            self.score_url,
            {"score": 7, "layout": "grid", "sort": "title"},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app/components/score_editor.html")
        self.low_movie.refresh_from_db()
        self.assertEqual(self.low_movie.score, 7)
        # Not sorted by score -> no re-sort needed.
        self.assertNotIn("HX-Trigger", response.headers)

    def test_inline_update_sorted_by_score_triggers_reorder(self):
        """An inline edit while sorting by score asks the list to re-sort."""
        response = self.client.post(
            self.score_url,
            {"score": 10, "layout": "grid", "sort": "score"},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.low_movie.refresh_from_db()
        self.assertEqual(self.low_movie.score, 10)
        self.assertEqual(response.headers.get("HX-Trigger"), "mediaListReorder")

    def test_list_reflects_new_order_after_score_update(self):
        """After updating a score, refetching the score-sorted list is reordered."""
        # low_movie starts at 3 (below high_movie at 9); bump it to the top.
        self.client.post(
            self.score_url,
            {"score": 10, "layout": "grid", "sort": "score"},
            headers={"HX-Request": "true"},
        )

        response = self.client.get(
            self.list_url + "?layout=grid&sort=score",
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app/components/media_grid_items.html")
        ordered = list(response.context["media_list"])
        self.assertEqual(ordered[0].id, self.low_movie.id)
        self.assertEqual(ordered[1].id, self.high_movie.id)

    def test_inline_update_accepts_zero(self):
        """A rating of 0 is a valid selection from the picker."""
        response = self.client.post(
            self.score_url,
            {"score": 0, "layout": "table", "sort": "score"},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.low_movie.refresh_from_db()
        self.assertEqual(self.low_movie.score, 0)

    def test_non_htmx_update_still_returns_json(self):
        """Non-HTMX callers keep the original JSON contract."""
        response = self.client.post(self.score_url, {"score": 6})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "application/json")
        payload = response.json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["score"], 6)
        self.low_movie.refresh_from_db()
        self.assertEqual(self.low_movie.score, 6)

    def test_cannot_inline_edit_another_users_score(self):
        """Inline edits cannot target another user's media."""
        ext_item = Item.objects.create(
            media_id="680",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Their Movie",
            image="http://example.com/image.jpg",
        )
        ext_movie = Movie.objects.create(
            item=ext_item,
            user=self.external_user,
            status=Status.COMPLETED.value,
            score=5,
        )

        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": ext_movie.id,
                },
            ),
            {"score": 1, "layout": "grid", "sort": "score"},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 404)
        ext_movie.refresh_from_db()
        self.assertEqual(ext_movie.score, 5)
