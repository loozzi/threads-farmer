import asyncio
from src.agents.graphs.planning_graph import graph as planning_graph

async def main():
    profile_username = "_thao.gnart_" # input("profile username: ")
    idea_limit = 10 # int(input("number of idea: "))
    idea_style = "vui vẻ hài hước" # input("style of ideas: ")

    result = await planning_graph.ainvoke({
        "profile_id": profile_username,
        "idea_limit": idea_limit,
        "idea_style": idea_style,
    })

    # print(result['raw_products'])
    # print(result['profile_insight'])
    print(result['ideas'])

if __name__ == "__main__":
    asyncio.run(main())