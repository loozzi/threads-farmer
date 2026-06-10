from pydantic import BaseModel, ConfigDict, Field


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: int
    commission_rate: float
    sold_count: int
    product_url: str


class CreateProductRequest(BaseModel):
    name: str = Field(..., max_length=1024)
    price: int = Field(..., gt=0)
    commission_rate: float = Field(..., ge=0.0, le=1.0)
    sold_count: int = Field(default=0, ge=0)
    product_url: str = Field(..., max_length=2048)
