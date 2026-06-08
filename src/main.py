import asyncio
from src.agents.graphs.planning_graph import graph as planning_graph
from src.agents.schemas import Idea as IdeaSchema
from src.agents.nodes.planning.scoring_idea_node import ScoredIdeaItem
from src.core.database import db_session
from src.models.idea import Idea as IdeaModel


def save_ideas(profile_id: str, ideas: list[IdeaSchema], scored_ideas: list[ScoredIdeaItem]):
    scores_map = {s.idea_title: s for s in scored_ideas}

    with db_session() as db:
        for idea in ideas:
            scored = scores_map.get(idea.title)
            scores = scored.model_dump(exclude={"idea_title"}) if scored else None

            db.add(IdeaModel(
                profile_id=profile_id,
                title=idea.title,
                category=idea.category,
                content=idea.content,
                image_candidates=idea.image_candidates,
                product_url=idea.product_url,
                scheduled_at=idea.scheduled_at,
                scores=scores,
            ))
        db.commit()


async def main():
    profile_username = "_thao.gnart_" # input("profile username: ")
    idea_limit = 10 # int(input("number of idea: "))
    idea_style = "vui vẻ hài hước" # input("style of ideas: ")

    result = await planning_graph.ainvoke({
        "profile_id": profile_username,
        "idea_limit": idea_limit,
        "idea_style": idea_style,
    })

    save_ideas(profile_username, result["ideas"], result["scored_ideas"])
    print(f"Saved {len(result['ideas'])} ideas to database.")


if __name__ == "__main__":
    asyncio.run(main())