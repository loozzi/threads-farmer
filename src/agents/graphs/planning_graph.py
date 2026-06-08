from langgraph.graph import START, END, StateGraph


from src.agents.schemas.state import PlanningState
from src.agents.nodes.planning import (
    analysis_profile_insight_node, 
    analysis_social_insight_node, 
    generate_idea_node, 
    get_posts_node, 
    get_products_node, 
    get_profile_node, 
    scoring_idea_node
)



workflow = StateGraph(PlanningState)

# Add custom nodes
workflow.add_node(analysis_profile_insight_node)
workflow.add_node(analysis_social_insight_node)
workflow.add_node(generate_idea_node)
workflow.add_node(get_posts_node)
workflow.add_node(get_products_node)
workflow.add_node(get_profile_node)
workflow.add_node(scoring_idea_node)

# Add edge
workflow.add_edge(START, "get_posts_node")
workflow.add_edge(START, "get_products_node")
workflow.add_edge(START, "get_profile_node")
workflow.add_edge("get_products_node", "analysis_social_insight_node")
workflow.add_edge("get_posts_node", "analysis_social_insight_node")
workflow.add_edge("get_profile_node", "analysis_profile_insight_node")
workflow.add_edge("analysis_social_insight_node", "generate_idea_node")
workflow.add_edge("analysis_profile_insight_node", "generate_idea_node")
workflow.add_edge("generate_idea_node", "scoring_idea_node")
workflow.add_edge("scoring_idea_node", END)


graph = workflow.compile()

print(graph.get_graph().draw_mermaid())
