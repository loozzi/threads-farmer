from datetime import datetime, timezone


from src.agents.schemas import Post

def get_post_format(post: Post) -> str:
    time_posted = datetime.fromtimestamp(post.taken_at, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    post_type = ''
    if post.media_type == 1:
        post_type = 'image'
    elif post.media_type == 8:
        post_type = 'carousel'
    else:
        post_type = 'text only'

    return f"""### Post ID: {post.post_id}
        - Loại bài: {post_type}
        - Thời gian đăng: {time_posted}
        - Nội dung caption: {post.caption}
        - OCR từ ảnh: {post.accessibility_caption}
        - Like: {post.likes} | Reply: {post.replies} | Repost: {post.reposts} | Reshare: {post.reshares}
        - Reply/Like ratio: {post.replies/post.likes if post.likes else 0} | Repost/Like ratio: {post.reposts/post.likes if post.likes else 0}
        ---"""
