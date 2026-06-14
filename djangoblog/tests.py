from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from djangoblog.error_views import (
    get_popular_articles,
    permission_denied_view,
    server_error_view,
)
from djangoblog.test_base import BaseTestCase
from djangoblog.utils import *


class DjangoBlogTest(TestCase):
    def setUp(self):
        pass

    def test_utils(self):
        md5 = get_sha256('test')
        self.assertIsNotNone(md5)
        c = CommonMarkdown.get_markdown('''
        # Title1

        ```python
        import os
        ```

        [url](https://www.lylinux.net/)

        [ddd](http://www.baidu.com)


        ''')
        self.assertIsNotNone(c)
        d = {
            'd': 'key1',
            'd2': 'key2'
        }
        data = parse_dict_to_url(d)
        self.assertIsNotNone(data)


class Error404RecommendationTest(BaseTestCase):
    """404 页面推荐内容：热门文章 + 搜索框，且仅在 404 时展示"""

    NONEXISTENT_URL = '/__nonexistent_404_recommendation_test__/'

    def setUp(self):
        super().setUp()
        # 创建浏览量各异的文章，用于验证 Top-5 数量与排序
        self.popular = []
        for idx, views in enumerate([100, 80, 60, 40, 20, 5]):
            article = self.create_article(title=f'热门文章{idx}-{views}')
            article.views = views
            article.save()
            self.popular.append(article)

    def _recommendation_block(self, content):
        """从渲染结果中截取 404 推荐区块（侧边栏在 </main> 之后，需排除）"""
        start = content.find('id="error-recommendations"')
        if start == -1:
            return ''
        block = content[start:]
        end = block.find('</main>')
        return block[:end] if end != -1 else block

    def test_get_popular_articles_limit_and_order(self):
        """热门文章查询：数量受限且按浏览量降序"""
        articles = list(get_popular_articles(5))
        self.assertEqual(len(articles), 5)
        self.assertEqual([a.views for a in articles], [100, 80, 60, 40, 20])
        self.assertEqual(len(list(get_popular_articles(3))), 3)

    def test_404_renders_search_box_and_popular_articles(self):
        """404 页面展示搜索框和 Top-5 热门文章"""
        response = self.client.get(self.NONEXISTENT_URL)
        self.assertEqual(response.status_code, 404)
        content = response.content.decode()

        block = self._recommendation_block(content)
        self.assertTrue(block, '404 页面缺少推荐区块')
        # 搜索框：GET 表单 + name="q" 输入
        self.assertIn('name="q"', block)
        # Top-5 热门文章标题出现在推荐区块内
        for article in self.popular[:5]:
            self.assertIn(article.title, block)
        # 浏览量最低的第 6 篇不在推荐区块内（验证仅取 5 篇）
        self.assertNotIn(self.popular[-1].title, block)

    def test_recommendations_only_shown_on_404(self):
        """403/500 错误页面不展示推荐内容（模板被多种错误共用）"""
        request = self.factory.get(self.NONEXISTENT_URL)
        request.user = AnonymousUser()

        resp500 = server_error_view(request)
        self.assertEqual(resp500.status_code, 500)
        self.assertNotIn('id="error-recommendations"', resp500.content.decode())

        resp403 = permission_denied_view(request, exception=None)
        self.assertEqual(resp403.status_code, 403)
        self.assertNotIn('id="error-recommendations"', resp403.content.decode())
