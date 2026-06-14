from django.contrib.auth import get_user_model
from django.contrib.syndication.views import Feed
from django.utils import timezone
from django.utils.feedgenerator import Rss201rev2Feed

from blog.models import Article
from djangoblog.utils import CommonMarkdown, get_current_site


class DjangoBlogFeed(Feed):
    feed_type = Rss201rev2Feed

    description = '大巧无工,重剑无锋.'
    title = "且听风吟 大巧无工,重剑无锋. "
    link = "/feed/"
    # The guid is an opaque, URL-independent identifier (see item_guid),
    # so it must not be advertised as a permalink.
    item_guid_is_permalink = False

    def author_name(self):
        return get_user_model().objects.first().nickname

    def author_link(self):
        return get_user_model().objects.first().get_absolute_url()

    def items(self):
        return Article.objects.filter(type='a', status='p').order_by('-pub_time')[:5]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return CommonMarkdown.get_markdown(item.body)

    def feed_copyright(self):
        now = timezone.now()
        return "Copyright© {year} 且听风吟".format(year=now.year)

    def item_link(self, item):
        return item.get_absolute_url()

    def item_guid(self, item):
        # A globally unique and permanent identifier for the entry.
        # It is namespaced by the site domain (global uniqueness) and built
        # from the immutable primary key plus creation year, so it never
        # changes even if the article's URL/slug or routing changes. This
        # lets RSS readers deduplicate entries and detect updates reliably.
        domain = get_current_site().domain
        return 'tag:{domain},{year}:article:{id}'.format(
            domain=domain,
            year=item.creation_time.year,
            id=item.id,
        )
