from datetime import datetime, timezone
from typing import List, Tuple

from src.agents.schemas import PlanningState, Post
from src.agents.prompts.prompt_manager import load_prompt
from src.third_party.llm_factory import get_llm
from src.core.logger import get_logger


logger = get_logger(__name__)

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
        - Reply/Like ratio: {post.replies/post.likes} | Repost/Like ratio: {post.reposts/post.likes}
        - Thread length: {post.thread_info['self_thread_length']}
        ---"""

def build_prompt(posts: List[Post], niche_focus: str) -> Tuple[str, str]:
    analysis_system_prompt = load_prompt(
        module="planning",
        prompt_name="analysis_social_insight_system_prompt"
    )

    analysis_prompt = load_prompt(
        module="planning",
        prompt_name="analysis_social_insight_prompt"
    )

    posts_formated = '\n'.join(list(map(get_post_format, posts)))

    analysis_prompt = analysis_prompt.format(
        post_count=len(posts),
        niche_focus=niche_focus,
        posts_block = posts_formated
    )

    return analysis_system_prompt, analysis_prompt

def analysis_social_insight_node(state: PlanningState) -> PlanningState:
    llm = get_llm(
        provider='openai',
        model='gemini-advanced'
    )

    system_prompt, user_prompt = build_prompt(state['raw_posts'], niche_focus=state['idea_style'])

    logger.info(f"Inject {len(state['raw_posts'])} into prompt successfully")

    insight = llm.invoke([
        ('system', system_prompt),
        ('user', user_prompt)
    ])

    logger.info("Invoke llm success")


    return {
        "social_insight": insight.content
    }