import asyncio
from datetime import datetime

import gradio as gr
import pandas as pd

from src.agents.graphs.planning_graph import graph as planning_graph
from src.agents.schemas import Idea as IdeaSchema
from src.agents.nodes.planning.scoring_idea_node import ScoredIdeaItem
from src.core.database import db_session
from src.models.idea import Idea as IdeaModel


# ── DB helpers ────────────────────────────────────────────────────────────────

def save_ideas(profile_id: str, ideas: list[IdeaSchema], scored_ideas: list):
    with db_session() as db:
        for idea, scored in zip(ideas, scored_ideas):
            scores = (
                {k: v for k, v in scored.items() if k != "idea_title"}
                if isinstance(scored, dict)
                else scored.model_dump(exclude={"idea_title"})
            )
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


def load_ideas_from_db(profile_id: str = "") -> pd.DataFrame:
    with db_session() as db:
        query = db.query(IdeaModel)
        if profile_id.strip():
            query = query.filter(IdeaModel.profile_id == profile_id.strip())
        rows = query.order_by(IdeaModel.id.desc()).all()

    if not rows:
        return pd.DataFrame()

    records = []
    for r in rows:
        scores = r.scores or {}
        records.append({
            "ID": r.id,
            "Profile": r.profile_id,
            "Title": r.title,
            "Category": r.category,
            "Scheduled At": r.scheduled_at.strftime("%Y-%m-%d %H:%M") if r.scheduled_at else "",
            "Product URL": r.product_url or "",
            "Relevance": scores.get("relevance_score", ""),
            "Tone": scores.get("tone_score", ""),
            "Creativity": scores.get("creativity_score", ""),
            "Affiliate": scores.get("affiliate_naturalness_score", ""),
            "Virality": scores.get("virality_hook_score", ""),
            "CTA": scores.get("cta_clarity_score", ""),
            "Content": r.content,
        })
    return pd.DataFrame(records)


# ── Graph runner ──────────────────────────────────────────────────────────────

async def run_graph(profile_username: str, idea_limit: int, idea_style: str):
    result = await planning_graph.ainvoke({
        "profile_id": profile_username,
        "idea_limit": idea_limit,
        "idea_style": idea_style,
    })
    save_ideas(profile_username, result["ideas"], result["scored_ideas"])
    return result["ideas"], result["scored_ideas"]


def ideas_to_df(ideas: list[IdeaSchema], scored_ideas: list[ScoredIdeaItem]) -> pd.DataFrame:
    scores_map = {s.idea_title: s for s in scored_ideas}
    records = []
    for idea in ideas:
        s = scores_map.get(idea.title)
        records.append({
            "Title": idea.title,
            "Category": idea.category,
            "Scheduled At": idea.scheduled_at.strftime("%Y-%m-%d %H:%M") if idea.scheduled_at else "",
            "Product URL": idea.product_url or "",
            "Relevance": round(s.relevance_score, 2) if s else "",
            "Tone": round(s.tone_score, 2) if s else "",
            "Creativity": round(s.creativity_score, 2) if s else "",
            "Affiliate": round(s.affiliate_naturalness_score, 2) if s else "",
            "Virality": round(s.virality_hook_score, 2) if s else "",
            "CTA": round(s.cta_clarity_score, 2) if s else "",
            "Content": idea.content,
        })
    return pd.DataFrame(records)


# ── Gradio UI ─────────────────────────────────────────────────────────────────

def build_ui():
    with gr.Blocks(title="Threads Farmer", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 🌾 Threads Farmer — Idea Planner")

        with gr.Tabs():

            # ── Tab 1: Generate ───────────────────────────────────────────────
            with gr.Tab("Generate Ideas"):
                with gr.Row():
                    with gr.Column(scale=1):
                        inp_profile = gr.Textbox(label="Profile Username", placeholder="e.g. _thao.gnart_")
                        inp_limit = gr.Slider(label="Number of Ideas", minimum=1, maximum=30, value=10, step=1)
                        inp_style = gr.Textbox(label="Idea Style", placeholder="e.g. vui vẻ hài hước, chuyên sâu, lifestyle...")
                        btn_generate = gr.Button("Generate", variant="primary")
                        gen_status = gr.Textbox(label="Status", interactive=False)

                    with gr.Column(scale=3):
                        gen_table = gr.Dataframe(
                            label="Generated Ideas",
                            wrap=True,
                            interactive=False,
                        )

                def on_generate(profile, limit, style):
                    if not profile.strip():
                        return "⚠️ Please enter a profile username.", pd.DataFrame()
                    try:
                        ideas, scored = asyncio.run(run_graph(profile.strip(), int(limit), style))
                        df = ideas_to_df(ideas, scored)
                        return f"✅ Generated and saved {len(ideas)} ideas.", df
                    except Exception as e:
                        return f"❌ Error: {e}", pd.DataFrame()

                btn_generate.click(
                    fn=on_generate,
                    inputs=[inp_profile, inp_limit, inp_style],
                    outputs=[gen_status, gen_table],
                )

            # ── Tab 2: Browse DB ──────────────────────────────────────────────
            with gr.Tab("Browse Ideas"):
                with gr.Row():
                    db_profile_filter = gr.Textbox(label="Filter by Profile (leave empty for all)", scale=3)
                    btn_load = gr.Button("Load", variant="secondary", scale=1)

                db_table = gr.Dataframe(
                    label="Ideas in Database",
                    wrap=True,
                    interactive=False,
                )

                btn_load.click(
                    fn=load_ideas_from_db,
                    inputs=[db_profile_filter],
                    outputs=[db_table],
                )

                demo.load(fn=load_ideas_from_db, inputs=[], outputs=[db_table])

    return demo


if __name__ == "__main__":
    build_ui().launch()
