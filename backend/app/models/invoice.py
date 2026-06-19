from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

InvoiceStatus = Literal["draft", "sent", "paid", "overdue"]
PaymentProvider = Literal["razorpay", "stripe", "mock"]


class InvoiceLineItem(MongoModel):
    description: str
    quantity: float = 1
    rate: float = 0
    amount: float = 0


class InvoiceRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr = Field(alias="contactId")
    invoice_number: str = Field(alias="invoiceNumber")
    items: list[InvoiceLineItem]
    subtotal: float = 0
    tax: float = 0
    tax_rate: float = Field(default=18, alias="taxRate")
    amount: float = 0
    currency: str = "INR"
    status: InvoiceStatus = "draft"
    due_date: datetime = Field(alias="dueDate")
    payment_link: str = Field(default="", alias="paymentLink")
    payment_provider: PaymentProvider = Field(default="mock", alias="paymentProvider")
    provider_payment_id: str = Field(default="", alias="providerPaymentId")
    contact_name: str = Field(default="", alias="contactName")
    notes: str = ""
    sent_at: datetime | None = Field(default=None, alias="sentAt")
    paid_at: datetime | None = Field(default=None, alias="paidAt")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime | None = Field(default=None, alias="updatedAt")


class InvoiceCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")
    items: list[InvoiceLineItem]
    tax_rate: float = Field(default=18, alias="taxRate")
    currency: str = "INR"
    due_date: datetime = Field(alias="dueDate")
    notes: str = ""
    status: InvoiceStatus = "draft"


class InvoiceUpdate(MongoModel):
    contact_id: str | None = Field(default=None, alias="contactId")
    items: list[InvoiceLineItem] | None = None
    tax_rate: float | None = Field(default=None, alias="taxRate")
    currency: str | None = None
    due_date: datetime | None = Field(default=None, alias="dueDate")
    notes: str | None = None
    status: InvoiceStatus | None = None


class InvoiceSendRequest(MongoModel):
    channels: list[str] = Field(default_factory=lambda: ["email"])
    create_payment_link: bool = True
    payment_provider: PaymentProvider = Field(default="razorpay", alias="paymentProvider")


class InvoiceStatsResponse(MongoModel):
    total_outstanding: float = Field(alias="totalOutstanding")
    total_paid_month: float = Field(alias="totalPaidMonth")
    overdue_count: int = Field(alias="overdueCount")
    draft_count: int = Field(alias="draftCount")
    sent_count: int = Field(alias="sentCount")
    paid_count: int = Field(alias="paidCount")
    currency: str = "INR"
