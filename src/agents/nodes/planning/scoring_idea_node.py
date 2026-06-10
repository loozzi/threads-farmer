from typing import List

from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser

from src.agents.schemas import PlanningState, Idea, ScoredIdea
from src.agents.prompts.prompt_manager import load_prompt
from src.agents.utils.token_tracker import extract_usage
from src.third_party.llm_factory import get_llm
from src.core.logger import get_logger


logger = get_logger(__name__)


class ScoredIdeaItem(ScoredIdea):
    idea_title: str = Field(..., description="Title of the idea being scored.")


class ScoredIdeaList(BaseModel):
    scored_ideas: List[ScoredIdeaItem] = Field(..., description="List of scored ideas.")


def format_ideas_block(ideas: List[Idea]) -> str:
    lines = []
    for i, idea in enumerate(ideas, 1):
        lines.append(
            f"### Idea {i}: {idea.title}\n"
            f"- Category: {idea.category}\n"
            f"- Content: {idea.content}\n"
            f"- Product URL: {idea.product_url or 'N/A'}\n"
        )
    return "\n".join(lines)


def scoring_idea_node(state: PlanningState) -> dict:
    llm = get_llm(
        provider='openai',
        model='gemini-advanced'
    )
    parser = PydanticOutputParser(pydantic_object=ScoredIdeaList)

    system_prompt = load_prompt("planning", "scoring_idea_system_prompt")
    user_prompt = load_prompt("planning", "scoring_idea_prompt")

    formated_prompt = user_prompt.format(
        ideas_block=format_ideas_block(state["ideas"]),
        format_instructions=parser.get_format_instructions(),
    )

    logger.info("Scoring %d ideas...", len(state["ideas"]))

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=formated_prompt)]
    raw = llm.invoke(messages)
    result: ScoredIdeaList = parser.invoke(raw)

    logger.info(f"Scoring ideas success: {len(state['ideas'])} ideas")

    return {
        "scored_ideas": result.scored_ideas,
        "token_usage": [extract_usage(raw, "scoring_idea")],
    }
