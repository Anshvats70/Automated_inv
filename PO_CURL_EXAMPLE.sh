#!/bin/bash
# Purchase Order API - Complete cURL Example
# This shows the exact API call structure with your configuration

# Note: Replace {{API-TOKEN}} with your actual StockOne OAuth2 token

curl --location 'https://rzn1-be.stockone.com/api/v1/inbound/purchase_order/' \
--header 'Authorization: {{API-TOKEN}}' \
--header 'warehouse: up006_rbl_sul' \
--header 'Content-Type: application/json' \
--data '{
    "supplier_name": "up090_lko_mat",
    "supplier_reference": "up090_lko_mat",
    "po_reference": "PO-2025-001",
    "po_delivery_date": "15/10/2025",
    "po_type": "StockTransfer",
    "ship_to": "Warehouse Address, City, State",
    "items": [
        {
            "sku": "SKU001",
            "order_quantity": "100",
            "measurement_unit": "UNITS",
            "remarks": "Replenishment order",
            "aux_data": {
                "line_reference": "line_1",
                "manufacturer_name": "",
                "poitemno": "item_1"
            }
        },
        {
            "sku": "SKU002",
            "order_quantity": "50",
            "measurement_unit": "UNITS",
            "remarks": "Replenishment order",
            "aux_data": {
                "line_reference": "line_2",
                "manufacturer_name": "",
                "poitemno": "item_2"
            }
        }
    ]
}'

# For Stock Transfer (instead of normal PO), use:
# "po_type": "StockTransfer"

# How to get {{API-TOKEN}}:
# The token is automatically obtained by stockone_auth.py using OAuth2 client credentials
# Client ID: l8UrLm76SyAa2DgIASfTGyCZcG3BUz2rMZvRvq4r
# Token endpoint: https://rzn1-be.stockone.com/o/token/

