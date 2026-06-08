from src.agents.schemas.state import PlanningState


def get_products_node(state: PlanningState) -> dict:
    return {"raw_products": []}