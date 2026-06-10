from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.api.deps import get_db
from src.api.schemas.common import Pagination
from src.api.schemas.product import CreateProductRequest, ProductResponse
from src.models.product import Product as ProductModel

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=Pagination[ProductResponse])
def list_products(
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
):
    query = db.query(ProductModel)
    if search:
        query = query.filter(ProductModel.name.ilike(f"%{search}%"))

    total = query.count()
    items = query.order_by(ProductModel.id).offset((page - 1) * size).limit(size).all()

    return Pagination(
        items=[ProductResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(req: CreateProductRequest, db: Session = Depends(get_db)):
    product = ProductModel(**req.model_dump())
    db.add(product)
    db.commit()
    return ProductResponse.model_validate(product)


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(ProductModel, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
