from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app.models import (
    TV,
    Anime,
    Book,
    Item,
    MediaTypes,
    Movie,
    Sources,
    Status,
)


class SearchTrackedItemsViewTests(TestCase):
    """Test the search_tracked_items view."""

    def setUp(self):
        """Create users and tracked items."""
        self.credentials = {"username": "test", "password": "12345"}
        self.user = get_user_model().objects.create_user(**self.credentials)
        self.client.login(**self.credentials)

        self.other_user = get_user_model().objects.create_user(
            username="other",
            password="12345",
        )

        # Create items and media entries for self.user
        movie_item = Item.objects.create(
            media_id="1",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Inception",
            image="https://example.com/inception.jpg",
        )
        Movie.objects.create(
            item=movie_item,
            user=self.user,
            status=Status.COMPLETED.value,
        )

        anime_item = Item.objects.create(
            media_id="2",
            source=Sources.MAL.value,
            media_type=MediaTypes.ANIME.value,
            title="Attack on Titan",
            image="https://example.com/aot.jpg",
        )
        Anime.objects.create(
            item=anime_item,
            user=self.user,
            status=Status.IN_PROGRESS.value,
        )

        tv_item = Item.objects.create(
            media_id="3",
            source=Sources.TMDB.value,
            media_type=MediaTypes.TV.value,
            title="Breaking Bad",
            image="https://example.com/bb.jpg",
        )
        TV.objects.create(
            item=tv_item,
            user=self.user,
            status=Status.IN_PROGRESS.value,
        )

        # Create another item with a similar title for partial match tests
        movie_item2 = Item.objects.create(
            media_id="4",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Inception: Jump Right Into the Action",
            image="https://example.com/inc2.jpg",
        )
        Movie.objects.create(
            item=movie_item2,
            user=self.user,
            status=Status.COMPLETED.value,
        )

        # Create item for other user (should NOT appear in results)
        other_movie_item = Item.objects.create(
            media_id="5",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="Inception Other",
            image="https://example.com/other.jpg",
        )
        Movie.objects.create(
            item=other_movie_item,
            user=self.other_user,
            status=Status.COMPLETED.value,
        )

        self.url = reverse("search_tracked")

    def test_empty_query(self):
        """Empty query returns no results."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["results"], [])

    def test_single_char_query(self):
        """Single character query returns no results (below minimum length)."""
        response = self.client.get(self.url + "?q=i")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["results"], [])

    def test_valid_query_movie(self):
        """Valid query returns matching movies."""
        response = self.client.get(self.url + "?q=Inception")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["results"]), 2)
        titles = [r["title"] for r in data["results"]]
        self.assertIn("Inception", titles)
        self.assertIn("Inception: Jump Right Into the Action", titles)

    def test_valid_query_anime(self):
        """Valid query returns matching anime."""
        response = self.client.get(self.url + "?q=Attack")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["title"], "Attack on Titan")
        self.assertEqual(data["results"][0]["media_type"], MediaTypes.ANIME.value)

    def test_valid_query_tv(self):
        """Valid query returns matching TV shows."""
        response = self.client.get(self.url + "?q=Breaking")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["title"], "Breaking Bad")
        self.assertEqual(data["results"][0]["media_type"], MediaTypes.TV.value)

    def test_case_insensitive(self):
        """Search is case-insensitive."""
        response = self.client.get(self.url + "?q=inception")
        data = response.json()
        self.assertEqual(len(data["results"]), 2)

    def test_no_results(self):
        """Query with no matches returns empty list."""
        response = self.client.get(self.url + "?q=NonExistent123")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["results"]), 0)

    def test_only_own_items(self):
        """Only the current user's tracked items are returned."""
        # "Inception Other" belongs to other_user, should not appear
        response = self.client.get(self.url + "?q=Inception Other")
        data = response.json()
        for result in data["results"]:
            self.assertNotEqual(result["title"], "Inception Other")

    def test_result_structure(self):
        """Each result contains media_type, title, url, icon_svg, icon_color."""
        response = self.client.get(self.url + "?q=Breaking")
        data = response.json()
        self.assertEqual(len(data["results"]), 1)
        result = data["results"][0]
        self.assertIn("media_type", result)
        self.assertIn("title", result)
        self.assertIn("url", result)
        self.assertIn("icon_svg", result)
        self.assertIn("icon_color", result)
        self.assertTrue(result["url"].startswith("/"))

    def test_not_logged_in_redirects(self):
        """Unauthenticated users are redirected to login."""
        self.client.logout()
        response = self.client.get(self.url + "?q=test")
        self.assertEqual(response.status_code, 302)

    def test_whitespace_only_query(self):
        """Whitespace-only query returns no results."""
        response = self.client.get(self.url + "?q=   ")
        data = response.json()
        self.assertEqual(data["results"], [])

    def test_multiple_media_types(self):
        """Query matching multiple media types returns results from all of them."""
        # Create a book with a title that partially matches an existing movie
        book_item = Item.objects.create(
            media_id="6",
            source=Sources.HARDCOVER.value,
            media_type=MediaTypes.BOOK.value,
            title="Inception and the Philosophy of Mind",
            image="https://example.com/book.jpg",
        )
        Book.objects.create(
            item=book_item,
            user=self.user,
            status=Status.PLANNING.value,
        )

        response = self.client.get(self.url + "?q=Inception")
        data = response.json()
        # 2 movies + 1 book = 3 results
        self.assertEqual(len(data["results"]), 3)
        media_types = {r["media_type"] for r in data["results"]}
        self.assertIn(MediaTypes.MOVIE.value, media_types)
        self.assertIn(MediaTypes.BOOK.value, media_types)

    def test_limit_results(self):
        """Results are limited to 10 items."""
        # Create 12 more movies with "Test" in the title
        for i in range(12):
            item = Item.objects.create(
                media_id=f"100{i}",
                source=Sources.TMDB.value,
                media_type=MediaTypes.MOVIE.value,
                title=f"Test Movie {i}",
                image="https://example.com/test.jpg",
            )
            Movie.objects.create(
                item=item,
                user=self.user,
                status=Status.COMPLETED.value,
            )

        response = self.client.get(self.url + "?q=Test")
        data = response.json()
        self.assertLessEqual(len(data["results"]), 10)
