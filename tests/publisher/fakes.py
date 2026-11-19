from src.publisher.base import Page, PublishedPost, PublishingLimit, ThreadsPost


class FakePublisher:
    """Ghi lại các lần gọi; hạn mức cấu hình được."""

    def __init__(self, posts_left: int = 250, replies_left: int = 1000):
        self.calls: list[tuple] = []
        self.limit = PublishingLimit(
            post_used=250 - posts_left, post_total=250,
            reply_used=1000 - replies_left, reply_total=1000,
        )
        self.raise_on: dict[str, Exception] = {}

    def _rec(self, name, *args):
        if name in self.raise_on:
            raise self.raise_on[name]
        self.calls.append((name, *args))
        return PublishedPost(id="P1")

    def publish_text(self, text, link_attachment=None):
        return self._rec("publish_text", text, link_attachment)

    def publish_image(self, image_url, text=None):
        return self._rec("publish_image", image_url, text)

    def publish_carousel(self, image_urls, text=None):
        return self._rec("publish_carousel", image_urls, text)

    def reply(self, to_post_id, text, image_url=None):
        return self._rec("reply", to_post_id, text, image_url)

    def quote(self, post_id, text):
        return self._rec("quote", post_id, text)

    def repost(self, post_id):
        return self._rec("repost", post_id)

    def delete(self, post_id):
        self._rec("delete", post_id)

    def _page(self, name, *args):
        self._rec(name, *args)
        return Page[ThreadsPost](items=[ThreadsPost(id="R1", text="hi")])

    def get_my_posts(self, limit=25, cursor=None):
        return self._page("get_my_posts", limit, cursor)

    def get_replies(self, post_id, limit=25, cursor=None):
        return self._page("get_replies", post_id, limit, cursor)

    def get_conversation(self, post_id, limit=25, cursor=None):
        return self._page("get_conversation", post_id, limit, cursor)

    def get_mentions(self, limit=25, cursor=None):
        return self._page("get_mentions", limit, cursor)

    def search(self, query, limit=25):
        return self._page("search", query, limit).items

    def hide_reply(self, reply_id, hide=True):
        self._rec("hide_reply", reply_id, hide)

    def get_post_insights(self, post_id):
        self._rec("get_post_insights", post_id)
        return {"views": 1}

    def get_account_insights(self):
        self._rec("get_account_insights")
        return {"followers_count": 2}

    def get_publishing_limit(self):
        if "get_publishing_limit" in self.raise_on:
            raise self.raise_on["get_publishing_limit"]
        return self.limit

    def like(self, post_id):
        self._rec("like", post_id)

    def follow(self, user_id):
        self._rec("follow", user_id)
