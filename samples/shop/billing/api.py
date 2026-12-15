from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()


class RefundRequest(BaseModel):
    order_id: int
    amount: float
    reason: str


class PaymentRequest(BaseModel):
    order_id: int
    amount: float
    currency: str
    card_token: str


class Payment(BaseModel):
    payment_id: str
    order_id: int
    amount: float
    currency: str
    status: str


@app.post("/payments", response_model=Payment)
def take_payment(body: PaymentRequest):
    """Charge a card for an order."""


@app.get("/payments/{payment_id}", response_model=Payment)
def get_payment(payment_id: str):
    """Get one payment and its status."""


@app.post("/payments/refunds")
def create_refund(body: RefundRequest):
    """Create a refund against an order's payment."""


@app.get("/invoices/{order_id}/pdf")
def invoice_pdf(order_id: int):
    """Invoice for an order as a PDF download."""


@app.get("/invoices")
def list_invoices(customer_id: int, year: int):
    """List the invoices of a customer for a year."""
