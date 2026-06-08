from pydantic import BaseModel, Field


class Product(BaseModel):
    name: str = Field(..., max_length=1024)
    price: int = Field(..., ge=0)
    commission_rate: float = Field(..., ge=0)
    sold_count: int = Field(..., ge=0)
    product_url: str = Field(..., max_length=2048)
