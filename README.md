# Mercado Livre Profitability & Fee Leakage Auditor (APIFY)

Automates SKU-level net margin calculations by cross-referencing dynamic marketplace fees, shipping category dimensions, and regional ICMS/ST tax rules. It identifies financial leakage where sellers are losing money due to misclassified shipping weights or platform fee updates.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/apify/mercado-livre-profitability-fee-leakage-audi
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/apify/mercado-livre-profitability-fee-leakage-audi/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/apify/mercado-livre-profitability-fee-leakage-audi`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/mercado-livre-profitability-fee-leakage-audi/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
