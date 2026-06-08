from typing import List
from sqlalchemy.orm import Session

from src.agents.schemas import PlanningState, Product
from src.core.database import db_session
from src.models import Product as ProductModel


# TODO: Implement more filter
def get_products(db: Session, limit: int = 10) -> List[Product]:
    query = db.query(ProductModel).filter()

    rows = query.order_by((ProductModel.commission_rate * ProductModel.price).desc()).limit(limit).all()
    return [Product.model_validate(row.__dict__) for row in rows]

def get_products_node(state: PlanningState) -> dict:
    with db_session() as db:
        products = get_products(db, limit=300)
    return {"raw_products": products}