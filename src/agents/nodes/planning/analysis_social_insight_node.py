from typing import List, Tuple

from src.agents.schemas import PlanningState, Post
from src.agents.prompts.prompt_manager import load_prompt
from src.agents.utils.post_format_prompt import get_post_format
from src.agents.utils.token_tracker import extract_usage
from src.third_party.llm_factory import get_llm
from src.core.logger import get_logger


logger = get_logger(__name__)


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

    logger.info(f"Inject {len(state['raw_posts'])} posts into prompt successfully")

    insight = llm.invoke([
        ('system', system_prompt),
        ('user', user_prompt)
    ])

    logger.info("Invoke llm success")

    return {
        "social_insight": insight.content,
        "token_usage": [extract_usage(insight, "analysis_social_insight")],
    }