import base64
import hmac
import json
import os
from typing import Annotated
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from checkout import connect, current_user, require_customer

router = APIRouter()


def credentials():
    key, secret = os.getenv("RAZORPAY_KEY_ID", ""), os.getenv("RAZORPAY_KEY_SECRET", "")
    if not key.startswith("rzp_test_") or not secret:
        raise HTTPException(503, "Razorpay test payment is not configured")
    return key, secret


def provider(path, payload=None):
    key, secret = credentials()
    encoded = base64.b64encode(f"{key}:{secret}".encode()).decode()
    request = Request(
        f"https://api.razorpay.com/v1/{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": f"Basic {encoded}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=6) as response:
            return json.load(response)
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(502, "Razorpay test service did not confirm the request") from exc


def payable_order(db, order_id, user_id):
    require_customer(db, user_id)
    row = db.execute(
        "SELECT status, total_paise FROM orders WHERE id = %s AND customer_id = %s FOR UPDATE",
        (order_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Order not found")
    return row


@router.post("/orders/{order_id}/payment")
def create_payment(order_id: UUID, user_id: Annotated[UUID, Depends(current_user)]):
    key, _ = credentials()
    with connect() as db:
        order = payable_order(db, order_id, user_id)
        if order["status"] not in {"confirmed", "ready"}:
            raise HTTPException(409, "Only confirmed or ready orders can start payment")
        existing = db.execute("SELECT * FROM test_payments WHERE order_id = %s", (order_id,)).fetchone()
        if existing and existing["captured_at"]:
            raise HTTPException(409, "This order is already paid")
        amount = order["total_paise"]
        if existing:
            remote_id = existing["provider_order_id"]
        else:
            try:
                rate = int(os.getenv("TEST_COMMISSION_BPS", "0"))
            except ValueError as exc:
                raise HTTPException(503, "Commission configuration is invalid") from exc
            if not 0 <= rate <= 10000:
                raise HTTPException(503, "Commission configuration is invalid")
            remote = provider("orders", {"amount": amount, "currency": "INR", "receipt": order_id.hex})
            remote_id = remote.get("id")
            if not remote_id or remote.get("amount") != amount or remote.get("currency") != "INR":
                raise HTTPException(502, "Razorpay returned a mismatched order")
            db.execute(
                """
                INSERT INTO test_payments (order_id, provider_order_id, amount_paise, commission_bps, commission_paise)
                VALUES (%s, %s, %s, %s, %s)
                """, (order_id, remote_id, amount, rate, (amount * rate + 5000) // 10000),
            )
        return {"key": key, "order_id": remote_id, "amount": amount, "currency": "INR"}


class PaymentProof(BaseModel):
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]+$", max_length=100)
    razorpay_order_id: str = Field(pattern=r"^order_[A-Za-z0-9]+$", max_length=100)
    razorpay_signature: str = Field(pattern=r"^[a-f0-9]{64}$")


@router.post("/orders/{order_id}/payment/verify")
def verify_payment(
    order_id: UUID, proof: PaymentProof, user_id: Annotated[UUID, Depends(current_user)],
):
    _, secret = credentials()
    with connect() as db:
        order = payable_order(db, order_id, user_id)
        payment = db.execute("SELECT * FROM test_payments WHERE order_id = %s", (order_id,)).fetchone()
        if not payment or payment["provider_order_id"] != proof.razorpay_order_id:
            raise HTTPException(409, "Payment does not belong to this order")
        message = f"{payment['provider_order_id']}|{proof.razorpay_payment_id}".encode()
        expected = hmac.digest(secret.encode(), message, "sha256").hex()
        if not hmac.compare_digest(expected, proof.razorpay_signature):
            raise HTTPException(400, "Payment proof did not verify")
        if payment["captured_at"]:
            if payment["provider_payment_id"] != proof.razorpay_payment_id:
                raise HTTPException(409, "A different payment is already recorded")
            return {"status": "test_paid"}
        if order["status"] not in {"confirmed", "ready"}:
            raise HTTPException(409, "Order no longer accepts payment")
        remote = provider(f"payments/{proof.razorpay_payment_id}")
        if (remote.get("id"), remote.get("order_id"), remote.get("amount"), remote.get("currency"), remote.get("status")) != (
            proof.razorpay_payment_id, payment["provider_order_id"], payment["amount_paise"], "INR", "captured",
        ):
            raise HTTPException(409, "Captured payment has not been confirmed for this order")
        db.execute(
            "UPDATE test_payments SET provider_payment_id = %s, captured_at = now() WHERE order_id = %s",
            (proof.razorpay_payment_id, order_id),
        )
        return {"status": "test_paid"}
