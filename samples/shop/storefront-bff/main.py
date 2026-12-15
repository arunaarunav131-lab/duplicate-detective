from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

app = FastAPI()
router = APIRouter(prefix="/bff")


class Product(BaseModel):
    sku: str
    name: str
    description: str
    price: float
    in_stock: bool


class BasketLine(BaseModel):
    sku: str
    quantity: int


class Checkout(BaseModel):
    customer_id: int
    lines: list[BasketLine]
    shipping_address: str
    coupon_code: str | None = None


class AddressForm(BaseModel):
    line1: str
    line2: str
    city: str
    postcode: str
    country: str


class OrderView(BaseModel):
    order_id: int
    status: str
    total_amount: float
    created_at: str


@router.get("/products/{sku}", response_model=Product)
def product_details(sku: str):
    """Product page: name, description, price and availability."""


@router.get("/products")
def search_products(q: str, category: str = "", page: int = 0) -> list[Product]:
    """Search the catalogue by keyword."""


@router.post("/checkout", response_model=OrderView)
def place_order(basket: Checkout):
    """Place an order for the items in the basket."""


@router.get("/my-orders")
def my_orders(customer_id: int, page: int = 0) -> list[OrderView]:
    """Order history for the signed-in customer."""


@router.get("/account/{customer_id}/address-book")
def address_book(customer_id: int) -> list[AddressForm]:
    """Saved delivery addresses shown at checkout."""


@router.post("/basket/{basket_id}/lines")
def add_to_basket(basket_id: str, line: BasketLine):
    """Add a product to the basket."""


app.include_router(router)
