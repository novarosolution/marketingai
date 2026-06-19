from datetime import datetime
from typing import Literal

from pydantic import Field

from app.models.common import MongoModel, ObjectIdStr
from app.models.invoice import InvoiceLineItem

EstimateStatus = Literal["draft", "sent", "accepted", "declined", "expired", "converted"]


class EstimateRead(MongoModel):
    id: ObjectIdStr = Field(alias="_id")
    client_id: ObjectIdStr = Field(alias="clientId")
    contact_id: ObjectIdStr = Field(alias="contactId")
    estimate_number: str = Field(alias="estimateNumber")
    items: list[InvoiceLineItem]
    subtotal: float = 0
    tax: float = 0
    tax_rate: float = Field(default=18, alias="taxRate")
    amount: float = 0
    currency: str = "INR"
    status: EstimateStatus = "draft"
    valid_until: datetime = Field(alias="validUntil")
    contact_name: str = Field(default="", alias="contactName")
    notes: str = ""
    invoice_id: str = Field(default="", alias="invoiceId")
    sent_at: datetime | None = Field(default=None, alias="sentAt")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime | None = Field(default=None, alias="updatedAt")


class EstimateCreate(MongoModel):
    client_id: str = Field(alias="clientId")
    contact_id: str = Field(alias="contactId")
    items: list[InvoiceLineItem]
    tax_rate: float = Field(default=18, alias="taxRate")
    currency: str = "INR"
    valid_until: datetime = Field(alias="validUntil")
    notes: str = ""
    status: EstimateStatus = "draft"


class EstimateUpdate(MongoModel):
    contact_id: str | None = Field(default=None, alias="contactId")
    items: list[InvoiceLineItem] | None = None
    tax_rate: float | None = Field(default=None, alias="taxRate")
    currency: str | None = None
    valid_until: datetime | None = Field(default=None, alias="validUntil")
    notes: str | None = None
    status: EstimateStatus | None = None


class EstimateSendRequest(MongoModel):
    channels: list[str] = Field(default_factory=lambda: ["email"])
