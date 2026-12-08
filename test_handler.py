import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

@pytest.fixture
def base_tenant():
    return {"tenant_id": "tenant_123"}

def test_calculate_sku_net_margin_default_payload(base_tenant):
    """Verifies primary action with standard B2B payload."""
    payload = {
        "sku_id": "MLB349201842",
        "price": 200.0,
        "cost_of_goods_sold": 85.5,
        "listing_type": "premium",
        "shipping_method": "mercado_envios_full",
        "origin_state": "SP"
    }
    result = execute_action("calculate_sku_net_margin", payload, base_tenant)
    
    # Math: 200 - 85.5 - (200*0.16=32) - 15 - (200*0.18=36) = 31.5
    assert result["sku_id"] == "MLB349201842"
    assert result["net_profit"] == 31.50
    assert result["breakdown"]["fee"] == 32.00
    assert result["breakdown"]["tax"] == 36.00
    assert result["status"] == "healthy"
    assert result["tenant_id"] == "tenant_123"
    assert "timestamp" in result

def test_secondary_actions_edge_cases(base_tenant):
    """Verifies anomaly detection and tax simulation with edge values."""
    # Anomaly test: weight 10kg * 12.5 = 125.0. Actual 150.0. Variance 25.0 (> 5.0)
    anomaly_payload = {"declared_weight_kg": 10, "actual_shipping_charged": 150.0}
    res_anomaly = execute_action("detect_shipping_fee_anomalies", anomaly_payload, base_tenant)
    assert res_anomaly["anomaly_detected"] is True
    assert res_anomaly["variance"] == 25.0
    
    # Tax simulation test
    tax_payload = {"price": 1000.0}
    res_tax = execute_action("simulate_tax_impact_by_region", tax_payload, base_tenant)
    assert res_tax["SP"] == 180.00
    assert res_tax["RJ"] == 200.00

def test_handle_webhook_logic(base_tenant):
    """Verifies webhook routing for critical events."""
    payload = {"sku_id": "TEST_001", "price": 100.0}
    
    # Critical event
    res_crit = handle_webhook("order.created", payload, base_tenant)
    assert res_crit["handled"] is True
    assert "audit_data" in res_crit
    assert res_crit["audit_data"]["sku_id"] == "TEST_001"
    
    # Non-critical event
    res_non = handle_webhook("order.updated", payload, base_tenant)
    assert res_non["handled"] is False
    assert "audit_data" not in res_non

def test_boundary_and_invalid_values(base_tenant):
    """Verifies resilience against zero, negative, and malformed inputs."""
    # Zero price should not crash, margin should be 0.0
    payload = {"price": 0, "cost_of_goods_sold": 0}
    result = execute_action("calculate_sku_net_margin", payload, base_tenant)
    assert result["margin_percentage"] == 0.0
    assert result["status"] == "leakage_detected"
    
    # Malformed input (strings instead of numbers)
    bad_payload = {"price": "invalid", "cost_of_goods_sold": "10.0"}
    result_bad = execute_action("calculate_sku_net_margin", bad_payload, base_tenant)
    assert isinstance(result_bad["net_profit"], float)
    
    # Unsupported action
    with pytest.raises(ValueError, match="Action invalid_action not supported"):
        execute_action("invalid_action", {}, base_tenant)

def test_shipping_logic_branching(base_tenant):
    """Verifies shipping cost branching logic."""
    # Full shipping
    res_full = execute_action("calculate_sku_net_margin", {"shipping_method": "mercado_envios_full"}, base_tenant)
    assert res_full["breakdown"]["shipping"] == 15.0
    
    # Standard shipping
    res_std = execute_action("calculate_sku_net_margin", {"shipping_method": "other"}, base_tenant)
    assert res_std["breakdown"]["shipping"] == 25.0