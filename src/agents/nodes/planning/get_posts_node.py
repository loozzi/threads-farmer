from src.agents.schemas.state import PlanningState


def get_posts_node(state: PlanningState) -> dict:
    print("get posts node", state)

    return {"raw_posts": []}