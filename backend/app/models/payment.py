"""
Rentillect — Rent Ledger, Utility Handover & Security Settlement Schemas (Phase 6 / Module 7)

Pydantic request/response models for:
  - Monthly rent payments (`IBFT`, `Raast`, `EasyPaisa/JazzCash`, `Crossed Cheque`, `Cash`)
  - Official statutory rent receipt issuance & rejection notes
  - Joint `move_in` / `move_out` electricity & gas meter handovers
  - Chained lease renewal with rent escalation
  - Automated security deposit settlement with live M8 maintenance deduction sync
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

PaymentStatus = Literal["unpaid", "pending_verification", "paid", "overdue", "waived"]
PaymentMethod = Literal[
    "ibft",
    "raast",
    "easypaisa_jazzcash",
    "crossed_cheque",
    "cash",
    "govt_treasury_direct",
]
HandoverType = Literal["move_in", "move_out"]
SettlementStatus = Literal["draft", "proposed", "accepted", "settled"]


class RentPaymentOut(BaseModel):
    """Single monthly rent row hydrated with short-lived signed storage URLs."""

    id: str
    lease_id: str
    period_month: int
    period_year: int
    due_date: str
    amount: float
    status: PaymentStatus
    is_past_due: bool = False
    payment_method: PaymentMethod | None = None
    transaction_ref: str | None = None
    proof_slip_path: str | None = None
    proof_slip_url: str | None = None
    receipt_document_id: str | None = None
    receipt_pdf_url: str | None = None
    submitted_at: str | None = None
    verified_by: str | None = None
    verified_at: str | None = None
    notes: str | None = None


class LeasePaymentsResponse(BaseModel):
    """Full monthly rent ledger for a lease with summary financial totals."""

    lease_id: str
    monthly_rent: float
    total_expected: float
    total_paid: float
    total_pending_verification: float
    total_unpaid: float
    paid_count: int
    total_count: int
    payments: list[RentPaymentOut] = Field(default_factory=list)


class PaymentVerifyRequest(BaseModel):
    """Landlord verification decision on a tenant-submitted rent slip."""

    action: Literal["approve", "reject"]
    notes: str | None = Field(default=None, max_length=600)


class PaymentVerifyResponse(BaseModel):
    """Result of landlord verification including auto-generated statutory receipt."""

    payment: RentPaymentOut
    receipt_document_id: str | None = None
    receipt_pdf_url: str | None = None
    chat_message_id: str | None = None


class UtilityHandoverOut(BaseModel):
    """Move-in or move-out electricity/gas meter reading record with signed photo URLs."""

    id: str
    lease_id: str
    handover_type: HandoverType
    electricity_meter_reading: float | None = None
    electricity_photo_path: str | None = None
    electricity_photo_url: str | None = None
    gas_meter_reading: float | None = None
    gas_photo_path: str | None = None
    gas_photo_url: str | None = None
    pending_utility_dues: float = 0.0
    property_condition_notes: str | None = None
    recorded_by: str
    recorded_by_name: str | None = None
    confirmed_by: str | None = None
    confirmed_by_name: str | None = None
    confirmed_at: str | None = None
    created_at: str | None = None


class LeaseHandoversResponse(BaseModel):
    """Paired move-in and move-out meter records plus computed consumption deltas."""

    lease_id: str
    move_in: UtilityHandoverOut | None = None
    move_out: UtilityHandoverOut | None = None
    electricity_units_consumed: float | None = None
    gas_units_consumed: float | None = None


class OtherDeductionItem(BaseModel):
    """Custom itemized deduction line added to a security deposit settlement."""

    reason: str = Field(..., min_length=2, max_length=200)
    amount: float = Field(..., ge=0, le=50_000_000)


class SettlementMaintenanceItem(BaseModel):
    """Completed tenant-liable repair ticket synced automatically from Module 8."""

    ticket_id: str
    description: str
    category: str | None = None
    actual_cost: float


class SettlementCreateRequest(BaseModel):
    """Landlord payload to compute/propose a security deposit settlement."""

    other_deductions: list[OtherDeductionItem] = Field(default_factory=list)
    status: Literal["draft", "proposed"] = "proposed"


class SettlementRespondRequest(BaseModel):
    """Tenant acceptance/dispute escalation or Landlord final settlement mark."""

    action: Literal["accept", "escalate", "settle"]
    reason: str | None = Field(default=None, max_length=1200)


class SecuritySettlementOut(BaseModel):
    """Stored security settlement row hydrated with signed Statement PDF URL."""

    id: str
    lease_id: str
    held_deposit: float
    unpaid_rent_deduction: float
    utility_dues_deduction: float
    maintenance_deduction: float
    other_deductions: list[OtherDeductionItem] = Field(default_factory=list)
    total_deductions: float
    net_refundable: float
    shortfall_amount: float = 0.0
    status: SettlementStatus
    settlement_pdf_id: str | None = None
    settlement_pdf_url: str | None = None
    settled_at: str | None = None
    maintenance_items: list[SettlementMaintenanceItem] = Field(default_factory=list)
    dispute_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class SettlementPreviewOut(BaseModel):
    """Live auto-computed deduction breakdown (available even before proposal)."""

    lease_id: str
    held_deposit: float
    unpaid_rent_deduction: float
    unpaid_periods_count: int
    utility_dues_deduction: float
    has_move_out_handover: bool
    maintenance_deduction: float
    maintenance_items: list[SettlementMaintenanceItem] = Field(default_factory=list)
    net_refundable_preview: float
    shortfall_preview: float
    settlement: SecuritySettlementOut | None = None


class LeaseRenewRequest(BaseModel):
    """Landlord payload to chain a renewal lease with rent escalation."""

    duration_months: int | None = Field(default=None, ge=1, le=60)
    annual_increment_pct: float | None = Field(default=None, ge=0, le=50)
    start_date: date | None = None
    payment_due_day: int | None = Field(default=None, ge=1, le=28)
    notice_period_days: int | None = Field(default=None, ge=7, le=180)
