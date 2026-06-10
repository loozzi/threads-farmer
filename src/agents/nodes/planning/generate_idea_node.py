from typing import List, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from src.agents.prompts.prompt_manager import load_prompt
from src.agents.schemas import Idea, PlanningState, Post, Product
from src.agents.utils.post_format_prompt import get_post_format
from src.agents.utils.token_tracker import extract_usage
from src.core.logger import get_logger
from src.third_party.llm_factory import get_llm

logger = get_logger(__name__)


class IdeaList(BaseModel):
    ideas: List[Idea] = Field(..., description="List of generated content ideas.")


def get_formated_product(product: Product) -> str:
    return f"""
    Tên sản phẩm: {product.name}
    Giá: {product.price}VND
    Tỉ lệ hoa hồng: {product.commission_rate}
    Link sản phẩm: {product.product_url}
    ----
    """


def build_prompt(social_insight: str, profile_insight: str, products: List[Product], raw_posts: List[Post], limit: int, format_instructions: str) -> Tuple[str, str]:
    system_prompt = load_prompt("planning", "generate_idea_system_prompt")
    user_prompt = load_prompt("planning", "generate_idea_prompt")

    products_block = "\n".join(list(map(get_formated_product, products)))
    raw_posts_block = "\n".join(list(map(get_post_format, raw_posts)))

    formated_prompt = user_prompt.format(
        social_insight_report=social_insight,
        account_insight_report=profile_insight,
        products_block=products_block,
        posts_block=raw_posts_block,
        limit=limit,
        format_instructions=format_instructions,
    )
    return system_prompt, formated_prompt


def generate_idea_node(state: PlanningState) -> dict:
    llm = get_llm(
        provider='openai',
        model='gemini-advanced'
    )
    parser = PydanticOutputParser(pydantic_object=IdeaList)

    system_prompt, user_prompt = build_prompt(
        state['social_insight'],
        state['profile_insight'],
        state['raw_products'],
        state['raw_posts'],
        state['idea_limit'],
        format_instructions=parser.get_format_instructions(),
    )

    logger.info("Inject insight into prompt successfully. Start generate ideas...")

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    raw = llm.invoke(messages)
    result: IdeaList = parser.invoke(raw)

    return {
        "ideas": result.ideas,
        "token_usage": [extract_usage(raw, "generate_idea")],
    }
