#!/usr/bin/env python
# encoding: utf-8

"""
Django Blog 统一错误处理视图
提供统一的错误页面渲染，减少重复代码
"""

import logging
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)


def render_error_page(request, status_code, message, exception=None, extra_context=None):
    """
    通用错误页面渲染函数

    统一处理各种 HTTP 错误，提供一致的错误页面展示

    Args:
        request: HTTP 请求对象
        status_code: HTTP 状态码（404, 403, 500等）
        message: 错误消息（支持国际化）
        exception: 异常对象（可选），会被记录到日志
        extra_context: 额外的模板上下文（可选）。错误页面模板被
            404/403/500 共用，仅在需要时（如 404 推荐内容）传入。

    Returns:
        HttpResponse: 渲染后的错误页面

    Usage:
        def my_error_handler(request, exception):
            return render_error_page(request, 404, "Page not found", exception)
    """
    if exception:
        logger.error(
            f'HTTP {status_code} Error: {exception}',
            exc_info=True,
            extra={
                'request': request,
                'status_code': status_code
            }
        )

    context = {
        'message': message,
        'statuscode': str(status_code)
    }
    if extra_context:
        context.update(extra_context)

    return render(
        request,
        'blog/error_page.html',
        context,
        status=status_code
    )


def get_popular_articles(limit=5):
    """
    获取热门文章（按浏览量降序的已发布文章）

    用于 404 页面向迷路的访客推荐内容。查询条件与侧边栏“热门文章”
    保持一致，并命中 Article 的 (status, -views) 索引。

    Args:
        limit: 返回的文章数量，默认 5

    Returns:
        QuerySet[Article]: 浏览量最高的若干已发布文章
    """
    from blog.models import Article
    return Article.objects.filter(
        status='p'
    ).select_related('author', 'category').order_by('-views')[:limit]


def page_not_found_view(request, exception, template_name='blog/error_page.html'):
    """
    404 错误页面处理器

    当用户访问不存在的页面时显示，并额外推荐热门文章帮助访客
    快速找到有用内容（仅 404 页面展示推荐内容）。

    Args:
        request: HTTP 请求对象
        exception: 异常对象
        template_name: 模板名称（保留参数以兼容 Django 标准）

    Returns:
        HttpResponse: 404 错误页面
    """
    return render_error_page(
        request,
        404,
        _('Sorry, the page you requested is not found, please click the home page to see other?'),
        exception,
        extra_context={'hot_articles': get_popular_articles(5)}
    )


def server_error_view(request, template_name='blog/error_page.html'):
    """
    500 错误页面处理器

    当服务器内部错误时显示

    Args:
        request: HTTP 请求对象
        template_name: 模板名称（保留参数以兼容 Django 标准）

    Returns:
        HttpResponse: 500 错误页面
    """
    return render_error_page(
        request,
        500,
        _('Sorry, the server is busy, please click the home page to see other?')
    )


def permission_denied_view(request, exception, template_name='blog/error_page.html'):
    """
    403 错误页面处理器

    当用户无权限访问时显示

    Args:
        request: HTTP 请求对象
        exception: 异常对象
        template_name: 模板名称（保留参数以兼容 Django 标准）

    Returns:
        HttpResponse: 403 错误页面
    """
    return render_error_page(
        request,
        403,
        _('Sorry, you do not have permission to access this page?'),
        exception
    )


def bad_request_view(request, exception, template_name='blog/error_page.html'):
    """
    400 错误页面处理器

    当请求格式错误时显示

    Args:
        request: HTTP 请求对象
        exception: 异常对象
        template_name: 模板名称（保留参数以兼容 Django 标准）

    Returns:
        HttpResponse: 400 错误页面
    """
    return render_error_page(
        request,
        400,
        _('Sorry, the request was invalid?'),
        exception
    )
