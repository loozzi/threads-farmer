import asyncio
from src.agents.graphs.planning_graph import graph as planning_graph

async def main():
    profile_username = "thaotrang" # input("profile username: ")
    idea_limit = 10 # int(input("number of idea: "))
    idea_style = "vui vẻ hài hước" # input("style of ideas: ")

    result = await planning_graph.ainvoke({
        "profile_id": profile_username,
        "idea_limit": idea_limit,
        "idea_style": idea_style,
    })

    for idea in result["scored_ideas"]:
        print(idea)

if __name__ == "__main__":
    asyncio.run(main())