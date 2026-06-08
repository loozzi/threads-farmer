from typing import List
from sqlalchemy.orm import Session

from src.agents.schemas import PlanningState, Product
from src.core.database import db_session
from src.models import Product as ProductModel


def get_products(db: Session, limit: int = 20) -> List[Product]:
    # Order by expected revenue (commission * price) then popularity (sold_count)
    rows = (
        db.query(ProductModel)
        .order_by(
            (ProductModel.commission_rate * ProductModel.price).desc(),
            ProductModel.sold_count.desc(),
        )
        .limit(limit)
        .all()
    )
    return [Product.model_validate(row.__dict__) for row in rows]


def get_products_node(state: PlanningState) -> dict:
    with db_session() as db:
        products = get_products(db)
    return {"raw_products": products}