"""Tests for the inline score editing feature on the media list page."""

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


class InlineScoreUpdateTests(TestCase):
    """Test inline score editing via HTMX on the media list page."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        self.item = Item.objects.create(
            media_id="10494",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Perfect Blue",
            image="http://example.com/image.jpg",
        )
        self.movie = Movie.objects.create(
            item=self.item,
            user=self.user,
            score=7,
            progress=1,
            status=Status.COMPLETED.value,
        )

    def test_htmx_score_update_returns_html_fragment(self):
        """Test that HTMX POST to update_media_score returns HTML, not JSON."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 9, "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(
            response.headers.get("Content-Type"),
            "application/json",
        )
        # Response should contain the score display HTML
        self.assertContains(response, f'id="score-{MediaTypes.MOVIE.value}-{self.movie.id}"')
        self.assertContains(response, "9")

    def test_htmx_score_update_persists_score(self):
        """Test that the score is actually saved to the database."""
        self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 9, "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.movie.refresh_from_db()
        self.assertEqual(self.movie.score, 9)

    def test_htmx_score_update_triggers_score_updated_event(self):
        """Test that the response includes HX-Trigger: scoreUpdated header."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 8},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.headers.get("HX-Trigger"), "scoreUpdated")

    def test_htmx_clear_score(self):
        """Test that sending empty score clears the score."""
        self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": "", "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.movie.refresh_from_db()
        self.assertIsNone(self.movie.score)

    def test_htmx_score_update_from_grid(self):
        """Test that from_grid=true returns component with grid positioning."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 5, "from_grid": "true"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        # Media has status COMPLETED, so score badge is at top-10 (below status badge)
        self.assertIn("absolute", content)
        self.assertIn("top-10", content)
        self.assertIn("left-2", content)

    def test_htmx_score_update_from_grid_no_status(self):
        """Test grid positioning when media has no status badge."""
        self.movie.status = None
        self.movie.save()

        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 5, "from_grid": "true"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("absolute", content)
        self.assertIn("top-2", content)
        self.assertIn("left-2", content)

    def test_htmx_score_update_from_table(self):
        """Test that from_grid=false returns component without grid positioning."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 5, "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("inline-flex items-center justify-center w-full", content)

    def test_non_htmx_score_update_returns_json(self):
        """Test that non-HTMX POST still returns JSON (backward compatibility)."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 8},
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["score"], 8)

    def test_cannot_update_another_users_score_htmx(self):
        """Test that HTMX score update returns 404 for another user's media."""
        other_user = get_user_model().objects.create_user(
            username="other", password="12345"
        )
        other_item = Item.objects.create(
            media_id="99999",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Other Movie",
            image="http://example.com/other.jpg",
        )
        other_movie = Movie.objects.create(
            item=other_item,
            user=other_user,
            score=5,
            progress=0,
            status=Status.PLANNING.value,
        )

        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": other_movie.id,
                },
            ),
            {"score": 10},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 404)
        other_movie.refresh_from_db()
        self.assertEqual(other_movie.score, 5)

    def test_htmx_response_contains_score_buttons(self):
        """Test that the HTMX response includes the score picker buttons."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": 5, "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        content = response.content.decode()
        # Check that buttons for scores 1-10 exist
        for i in range(1, 11):
            self.assertIn(f'"score": {i}', content)
        # Check that the clear button exists
        self.assertIn('"score": ""', content)

    def test_htmx_score_update_zero(self):
        """Test that setting score to 0 works correctly."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": "0", "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.score, 0)

    def test_htmx_invalid_score_returns_400(self):
        """Test that an invalid score value returns 400 Bad Request."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": "abc", "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 400)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.score, 7)  # unchanged

    def test_htmx_out_of_range_score_returns_400(self):
        """Test that a score outside 0-10 range returns 400 Bad Request."""
        response = self.client.post(
            reverse(
                "update_media_score",
                kwargs={
                    "media_type": MediaTypes.MOVIE.value,
                    "instance_id": self.movie.id,
                },
            ),
            {"score": "11", "from_grid": "false"},
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 400)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.score, 7)  # unchanged


class InlineScoreDisplayTests(TestCase):
    """Test the inline score display rendering on the media list page."""

    def setUp(self):
        """Create a user and log in."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

    def test_grid_view_contains_inline_score_component(self):
        """Test that the grid view renders the inline score component."""
        item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Shawshank Redemption",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            score=9,
            progress=1,
            status=Status.COMPLETED.value,
        )

        response = self.client.get(
            reverse("medialist", args=[self.user.username, MediaTypes.MOVIE.value])
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn(f'id="score-{MediaTypes.MOVIE.value}-', content)

    def test_table_view_contains_inline_score_component(self):
        """Test that the table view renders the inline score component."""
        item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Shawshank Redemption",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            score=9,
            progress=1,
            status=Status.COMPLETED.value,
        )

        response = self.client.get(
            reverse("medialist", args=[self.user.username, MediaTypes.MOVIE.value])
            + "?layout=table"
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn(f'id="score-{MediaTypes.MOVIE.value}-', content)

    def test_htmx_grid_partial_contains_inline_score(self):
        """Test that HTMX grid partial response contains inline score component."""
        item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Shawshank Redemption",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            score=9,
            progress=1,
            status=Status.COMPLETED.value,
        )

        response = self.client.get(
            reverse("medialist", args=[self.user.username, MediaTypes.MOVIE.value])
            + "?layout=grid",
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn(f'id="score-{MediaTypes.MOVIE.value}-', content)

    def test_htmx_table_partial_contains_inline_score(self):
        """Test that HTMX table partial response contains inline score component."""
        item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Shawshank Redemption",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            score=9,
            progress=1,
            status=Status.COMPLETED.value,
        )

        response = self.client.get(
            reverse("medialist", args=[self.user.username, MediaTypes.MOVIE.value])
            + "?layout=table",
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn(f'id="score-{MediaTypes.MOVIE.value}-', content)

    def test_media_without_score_shows_empty_editor(self):
        """Test that media with no score shows the empty score editor."""
        item = Item.objects.create(
            media_id="278",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="The Shawshank Redemption",
            image="http://example.com/image.jpg",
        )
        Movie.objects.create(
            item=item,
            user=self.user,
            score=None,
            progress=0,
            status=Status.PLANNING.value,
        )

        response = self.client.get(
            reverse("medialist", args=[self.user.username, MediaTypes.MOVIE.value])
            + "?layout=table",
            headers={"hx-request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        # Should have the score component even with no score
        self.assertIn(f'id="score-{MediaTypes.MOVIE.value}-', content)
        # Should have the clear button (x) and score picker
        self.assertIn("Rate this:", content)
