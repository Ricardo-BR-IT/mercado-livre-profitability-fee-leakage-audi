import json
import hashlib
import hmac
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import datetime, timezone
from typing import Any, Dict, Optional

ML_FEES = {"premium": Decimal("0.16"), "classic": Decimal("0.11")}
ICMS_STATE_MAP = {"SP": Decimal("0.18"), "RJ": Decimal("0.20"), "MG": Decimal("0.19"), "RS": Decimal("0.17")}
BASE_SHIPPING_COST = Decimal("15.00")

def _to_decimal(value: Any, default: str = "0.00") -> Decimal:
    """Safely converts input to Decimal for financial precision."""
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)

def calculate_sku_net_margin(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Calculates net margin with waterfall logic: Price - COGS - Fees - Shipping - Tax."""
    price = _to_decimal(payload.get("price", 100.0))
    cogs = _to_decimal(payload.get("cost_of_goods_sold", 0.0))
    fee_rate = ML_FEES.get(payload.get("listing_type", "classic"), Decimal("0.11"))
    
    fee_amount = (price * fee_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    shipping_cost = BASE_SHIPPING_COST if payload.get("shipping_method") == "mercado_envios_full" else Decimal("25.00")
    tax_rate = ICMS_STATE_MAP.get(payload.get("origin_state", "SP"), Decimal("0.18"))
    tax_amount = (price * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    
    net_profit = price - cogs - fee_amount - shipping_cost - tax_amount
    margin_pct = (net_profit / price * 100) if price > 0 else Decimal("0.00")
    
    return {
        "sku_id": payload.get("sku_id"),
        "breakdown": {"fee": float(fee_amount), "tax": float(tax_amount), "shipping": float(shipping_cost)},
        "net_profit": float(net_profit.quantize(Decimal("0.01"))),
        "margin_percentage": float(margin_pct.quantize(Decimal("0.01"))),
        "status": "healthy" if net_profit > 0 else "leakage_detected"
    }

def detect_shipping_fee_anomalies(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validates declared weight against actual shipping charges."""
    weight = float(payload.get("declared_weight_kg", 0))
    expected_cost = weight * 12.50
    actual_cost = float(payload.get("actual_shipping_charged", 0))
    return {
        "anomaly_detected": abs(actual_cost - expected_cost) > 5.0,
        "variance": round(actual_cost - expected_cost, 2),
        "expected_cost": round(expected_cost, 2)
    }

def simulate_tax_impact_by_region(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Projects tax liability across different Brazilian states."""
    price = _to_decimal(payload.get("price", 100.0))
    return {state: float((price * rate).quantize(Decimal("0.01"))) for state, rate in ICMS_STATE_MAP.items()}

def execute_action(action: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Routes actions to domain logic with context injection."""
    actions = {
        "calculate_sku_net_margin": calculate_sku_net_margin,
        "detect_shipping_fee_anomalies": detect_shipping_fee_anomalies,
        "simulate_tax_impact_by_region": simulate_tax_impact_by_region
    }
    if action not in actions:
        raise ValueError(f"Action {action} not supported. Use: {list(actions.keys())}")
    
    result = actions[action](payload)
    result.update({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tenant_id": tenant_ctx.get("tenant_id", "anonymous")
    })
    return result

def handle_webhook(event_type: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Processes Apify/Marketplace webhooks and triggers audit logic."""
    critical_events = {"order.created", "invoice.payment_failed", "PAYMENT_OVERDUE"}
    if event_type in critical_events:
        audit = execute_action("calculate_sku_net_margin", payload, tenant_ctx)
        return {"handled": True, "event_type": event_type, "audit_data": audit}
    return {"handled": False, "event_type": event_type}

def verify_signature(payload_str: str, secret: str, signature: str) -> bool:
    """Verifies HMAC-SHA256 signatures for incoming webhooks."""
    expected = hmac.new(secret.encode(), payload_str.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)