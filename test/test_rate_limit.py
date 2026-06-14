from app.utils.rate_limit import SlidingWindowRateLimiter


def test_allows_requests_under_limit():
    rl = SlidingWindowRateLimiter()
    for i in range(3):
        allowed, retry_after = rl.check('1.2.3.4', limit=3, window=60, now=i)
        assert allowed is True
        assert retry_after == 0


def test_blocks_requests_over_limit():
    rl = SlidingWindowRateLimiter()
    assert rl.check('ip', 2, 60, now=0)[0] is True
    assert rl.check('ip', 2, 60, now=1)[0] is True

    allowed, retry_after = rl.check('ip', 2, 60, now=2)
    assert allowed is False
    assert retry_after > 0


def test_window_slides():
    rl = SlidingWindowRateLimiter()
    # First request is allowed and fills the single-request window.
    assert rl.check('ip', 1, 10, now=0)[0] is True
    # A second request inside the window is rejected.
    assert rl.check('ip', 1, 10, now=5)[0] is False
    # Once the original request ages out, a new one is allowed again.
    assert rl.check('ip', 1, 10, now=11)[0] is True


def test_rejected_requests_do_not_extend_block():
    rl = SlidingWindowRateLimiter()
    assert rl.check('ip', 1, 10, now=0)[0] is True
    # Repeated rejected attempts must not push back the expiry of the window.
    assert rl.check('ip', 1, 10, now=3)[0] is False
    assert rl.check('ip', 1, 10, now=6)[0] is False
    assert rl.check('ip', 1, 10, now=11)[0] is True


def test_keys_are_isolated():
    rl = SlidingWindowRateLimiter()
    assert rl.check('a', 1, 60, now=0)[0] is True
    # A different key has its own independent budget.
    assert rl.check('b', 1, 60, now=0)[0] is True
    # The first key is still limited.
    assert rl.check('a', 1, 60, now=1)[0] is False


def test_retry_after_counts_down():
    rl = SlidingWindowRateLimiter()
    assert rl.check('ip', 1, 10, now=0)[0] is True
    _, retry_early = rl.check('ip', 1, 10, now=1)
    _, retry_late = rl.check('ip', 1, 10, now=8)
    assert retry_early > retry_late >= 1


def test_reset_clears_state():
    rl = SlidingWindowRateLimiter()
    assert rl.check('ip', 1, 60, now=0)[0] is True
    assert rl.check('ip', 1, 60, now=1)[0] is False
    rl.reset()
    assert rl.check('ip', 1, 60, now=2)[0] is True
