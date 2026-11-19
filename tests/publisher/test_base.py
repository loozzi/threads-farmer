from src.publisher.base import (
    AccountInactive,
    AccountNotFound,
    AuthExpired,
    CapabilityNotSupported,
    IdeaAlreadyExecuted,
    IdeaNotFound,
    Page,
    PublisherError,
    PublishingLimit,
    RateLimited,
    ThreadsApiError,
    ThreadsPost,
    ValidationFailed,
)


def test_publishing_limit_left():
    limit = PublishingLimit(post_used=240, post_total=250, reply_used=1000, reply_total=1000)
    assert limit.posts_left == 10
    assert limit.replies_left == 0


def test_errors_share_base():
    for exc in (
        AuthExpired, RateLimited, CapabilityNotSupported, ThreadsApiError,
        AccountNotFound, AccountInactive, IdeaNotFound, IdeaAlreadyExecuted, ValidationFailed,
    ):
        assert issubclass(exc, PublisherError)
    assert ThreadsApiError(190, "x").code == 190
    assert ThreadsApiError(190, "x").message == "x"


def test_page_generic():
    page = Page[ThreadsPost](items=[ThreadsPost(id="1")])
    assert page.next_cursor is None
    assert page.items[0].id == "1"
