"""
StockOne Purchase Order Generation Module
Generates Purchase Orders using StockOne API with proper authentication
"""
import logging
from typing import Dict, List, Optional, Any
import requests
from stockone_auth import StockOneClient
from dotenv import load_dotenv
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('stockone_po')

# Load environment variables
load_dotenv()


class StockOnePOGenerator:
    """Handles Purchase Order generation using StockOne API"""
    
    def __init__(self):
        self.stockone_client = StockOneClient()
        self.base_url = "https://rzn1-be.stockone.com/"
    
    def _get_measurement_unit_from_sku(self, sku_code: str) -> str:
        """
        Determine measurement unit from SKU code suffix
        
        Args:
            sku_code: SKU code (e.g., "ROZ18362-1KG", "ITEM001-PCS")
            
        Returns:
            str: Measurement unit (KG, PCS, UNITS, etc.)
        """
        sku_upper = sku_code.upper()
        
        # Check for specific patterns - order matters! Check longer patterns first
        # to avoid partial matches (e.g., check -1KG before -KG)
        
        # Weight units - check with numbers first
        if any(pattern in sku_upper for pattern in ['-KG', '_KG', 'KG']):
            # Check if it's actually a KG unit (not just "KG" in brand name)
            if any(pattern in sku_upper for pattern in ['-1KG', '-2KG', '-5KG', '-10KG', '-KG', '_KG']):
                return "KG"
        
        # Volume units - Liters (check before ML to avoid conflicts)
        import re
        if re.search(r'-\d+L\b|_\d+L\b|-L\b|_L\b|-LTR|-LITER', sku_upper):
            return "L"
        
        if any(pattern in sku_upper for pattern in ['-ML', '_ML', 'ML']):
            if any(pattern in sku_upper for pattern in ['-ML', '_ML', '-250ML', '-500ML', '-1000ML']):
                return "ML"
        
        # Gram units
        if any(pattern in sku_upper for pattern in ['-GM', '_GM', '-G', 'GM']):
            if any(pattern in sku_upper for pattern in ['-GM', '_GM', '-G', '-100GM', '-250GM', '-500GM', '-1000GM']):
                return "GM"
        
        # Pieces
        if '-PCS' in sku_upper or '_PCS' in sku_upper or '-PC' in sku_upper or 'PCS' in sku_upper:
            return "PCS"
        
        # Other units
        if '-BOX' in sku_upper or '_BOX' in sku_upper:
            return "BOX"
        elif '-PACK' in sku_upper or '_PACK' in sku_upper or '-PKT' in sku_upper:
            return "PACK"
        elif '-CASE' in sku_upper or '_CASE' in sku_upper:
            return "CASE"
        
        # Default to UNITS if no specific unit found
        return "UNITS"
        
    def generate_po_with_stockone_auth(
        self, 
        items: List[Dict], 
        warehouse: str = "up006_rbl_sul",
        supplier_name: str = "",
        supplier_reference: str = "",
        po_reference: str = "",
        po_delivery_date: str = "",
        po_type: str = "normal",
        ship_to: str = ""
    ) -> Dict[str, Any]:
        """
        Generate PO using StockOne authentication (OAuth2 client credentials)
        
        Args:
            items: List of items with SKU, quantity, and other details
            warehouse: Warehouse code (default: up006_rbl_sul)
            supplier_name: Supplier name
            supplier_reference: Supplier reference
            po_reference: Purchase Order reference number
            po_delivery_date: PO delivery date (format: DD/MM/YYYY)
            po_type: PO type - "normal" or "StockTransfer"
            ship_to: Shipping address
            
        Returns:
            Dict: PO creation response
        """
        try:
            logger.info(f"Generating PO for {len(items)} items using StockOne auth")
            
            # Format items according to API specification
            formatted_items = []
            for idx, item in enumerate(items, 1):
                # Get SKU and determine measurement unit from suffix
                sku_code = str(item.get('sku_code', '')).upper()
                measurement_unit = self._get_measurement_unit_from_sku(sku_code)
                
                formatted_item = {
                    "sku": sku_code,
                    "order_quantity": str(item.get('quantity', 0)),
                    "measurement_unit": measurement_unit,  # Auto-detected from SKU
                    "remarks": item.get('remarks', ''),
                    "aux_data": {
                        "line_reference": item.get('line_reference', f"line_{idx}"),
                        "manufacturer_name": item.get('manufacturer_name', ''),
                        "poitemno": item.get('poitemno', f"item_{idx}")
                    }
                }
                formatted_items.append(formatted_item)
                logger.info(f"  Item {idx}: {sku_code} -> {measurement_unit}")
            
            # Prepare PO payload according to API specification
            po_payload = {
                "supplier_name": supplier_name,
                "supplier_reference": supplier_reference,
                "po_reference": po_reference,
                "po_delivery_date": po_delivery_date,
                "po_type": po_type,
                "ship_to": ship_to,
                "items": formatted_items
            }
            
            # Make API call using StockOne client
            response = self.stockone_client.call_api(
                method='POST',
                endpoint='api/v1/inbound/purchase_order/',
                body=po_payload,
                headers={
                    'warehouse': warehouse
                }
            )
            
            logger.info("PO generated successfully using StockOne auth")
            return response
            
        except Exception as e:
            logger.error(f"Failed to generate PO with StockOne auth: {e}")
            raise
    
    def generate_po_with_firebase_auth(
        self, 
        items: List[Dict], 
        warehouse: str = "up006_rbl_sul",
        supplier_name: str = "",
        supplier_reference: str = "",
        po_reference: str = "",
        po_delivery_date: str = "",
        po_type: str = "normal",
        ship_to: str = "",
        refresh_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate PO using Firebase authentication
        
        Args:
            items: List of items with SKU, quantity, and other details
            warehouse: Warehouse code (default: up006_rbl_sul)
            supplier_name: Supplier name
            supplier_reference: Supplier reference
            po_reference: Purchase Order reference number
            po_delivery_date: PO delivery date (format: DD/MM/YYYY)
            po_type: PO type - "normal" or "StockTransfer"
            ship_to: Shipping address
            refresh_token: Firebase refresh token (if not provided, uses env var)
            
        Returns:
            Dict: PO creation response
        """
        try:
            logger.info(f"Generating PO for {len(items)} items using Firebase auth")
            
            # Get Firebase access token
            access_token = self._get_firebase_access_token(refresh_token)
            
            # Format items according to API specification
            formatted_items = []
            for idx, item in enumerate(items, 1):
                # Get SKU and determine measurement unit from suffix
                sku_code = str(item.get('sku_code', '')).upper()
                measurement_unit = self._get_measurement_unit_from_sku(sku_code)
                
                formatted_item = {
                    "sku": sku_code,
                    "order_quantity": str(item.get('quantity', 0)),
                    "measurement_unit": measurement_unit,  # Auto-detected from SKU
                    "remarks": item.get('remarks', ''),
                    "aux_data": {
                        "line_reference": item.get('line_reference', f"line_{idx}"),
                        "manufacturer_name": item.get('manufacturer_name', ''),
                        "poitemno": item.get('poitemno', f"item_{idx}")
                    }
                }
                formatted_items.append(formatted_item)
                logger.info(f"  Item {idx}: {sku_code} -> {measurement_unit}")
            
            # Prepare PO payload according to API specification
            po_payload = {
                "supplier_name": supplier_name,
                "supplier_reference": supplier_reference,
                "po_reference": po_reference,
                "po_delivery_date": po_delivery_date,
                "po_type": po_type,
                "ship_to": ship_to,
                "items": formatted_items
            }
            
            # Make API call with Firebase auth
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json',
                'warehouse': warehouse
            }
            
            url = f"{self.base_url}api/v1/inbound/purchase_order/"
            
            response = requests.post(
                url,
                json=po_payload,
                headers=headers,
                timeout=300
            )
            
            response.raise_for_status()
            result = response.json()
            
            logger.info("PO generated successfully using Firebase auth")
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate PO with Firebase auth: {e}")
            raise
    
    def _get_firebase_access_token(self, refresh_token: Optional[str] = None) -> str:
        """
        Get Firebase access token using refresh token
        
        Args:
            refresh_token: Firebase refresh token (if not provided, uses env var)
            
        Returns:
            str: Firebase access token
        """
        try:
            # Use provided token or get from environment
            token = refresh_token or os.getenv('FIREBASE_REFRESH_TOKEN')
            if not token:
                # Use the refresh token from your curl command as fallback
                token = "AMf-vBwuDcyi3Uyhhx1u9QuEJtnnRgcMC3x06S9WRFSVB8R3DLZDP36-ezs01zEa34pg7wdRC6D_1N2-mmdKwx6Hm53te4-yLPBQhwo0cPZPje6IPRj96DEFxcjVP8NhN982COAvQc7YjCNkFIxHgky2rkRxvrGWlX5GDPdAyc43aH6o2OFkgKwyFt08dq1XrJrepQGevu0h27Cg8rZJJsuXtuRGFCHeJeoSn4stYT9BBSfMELG1s5U"
            
            # Firebase token endpoint
            url = "https://securetoken.googleapis.com/v1/token"
            params = {
                'key': os.getenv('FIREBASE_API_KEY', 'AIzaSyBEEWROSUbSLVl9T3HHSp8VdgsU6oTrdFI')
            }
            
            headers = {
                'accept': '*/*',
                'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
                'content-type': 'application/x-www-form-urlencoded',
                'origin': 'https://web-dev.rozana.tech',
                'priority': 'u=1, i',
                'referer': 'https://web-dev.rozana.tech/',
                'sec-ch-ua': '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
                'sec-ch-ua-mobile': '?1',
                'sec-ch-ua-platform': '"Android"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'cross-site',
                'user-agent': 'Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36',
                'x-browser-channel': 'stable',
                'x-browser-copyright': 'Copyright 2025 Google LLC. All rights reserved.',
                'x-browser-validation': 'Hg4L+ikvx4e+Kz4C1Vi1rALvggw=',
                'x-browser-year': '2025',
                'x-client-data': 'CJO2yQEIo7bJAQipncoBCOrxygEIk6HLAQiko8sBCIagzQEY4eLOARjdgc8B',
                'x-client-version': 'Chrome/JsCore/11.9.1/FirebaseCore-web',
                'x-firebase-gmpid': '1:211080965257:web:3b917158271e9aa422aa58'
            }
            
            data = {
                'grant_type': 'refresh_token',
                'refresh_token': token
            }
            
            logger.info("Requesting Firebase access token")
            response = requests.post(url, params=params, headers=headers, data=data, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            access_token = result.get('access_token')
            
            if not access_token:
                raise ValueError("No access token in Firebase response")
            
            logger.info("Firebase access token acquired successfully")
            return access_token
            
        except Exception as e:
            logger.error(f"Failed to get Firebase access token: {e}")
            raise
    
    def generate_po_from_streamlit_data(
        self,
        selected_items_df,
        warehouse: str = "up006_rbl_sul",
        supplier_name: str = "",
        supplier_reference: str = "",
        po_reference: str = "",
        po_delivery_date: str = "",
        po_type: str = "normal",
        ship_to: str = "",
        auth_method: str = "stockone"  # "stockone" or "firebase"
    ) -> Dict[str, Any]:
        """
        Generate PO from Streamlit selected items data
        
        Args:
            selected_items_df: DataFrame with selected items from Streamlit
            warehouse: Warehouse code
            supplier_name: Supplier name
            supplier_reference: Supplier reference
            po_reference: Purchase Order reference number
            po_delivery_date: PO delivery date (format: DD/MM/YYYY)
            po_type: PO type - "normal" or "StockTransfer"
            ship_to: Shipping address
            auth_method: Authentication method ("stockone" or "firebase")
            
        Returns:
            Dict: PO creation response
        """
        try:
            # Convert Streamlit data to PO items format
            items = []
            for idx, row in selected_items_df.iterrows():
                items.append({
                    "sku_code": str(row.get('sku_id', row.get('SKU', ''))).upper(),  # Convert to uppercase
                    "quantity": int(row.get('ROQ', 0)),
                    "remarks": "",
                    "line_reference": f"line_{idx + 1}",
                    "manufacturer_name": "",
                    "poitemno": f"item_{idx + 1}"
                })
            
            logger.info(f"Converted {len(items)} items for PO generation")
            
            # Generate PO using specified auth method
            if auth_method.lower() == "firebase":
                return self.generate_po_with_firebase_auth(
                    items, warehouse, supplier_name, supplier_reference,
                    po_reference, po_delivery_date, po_type, ship_to
                )
            else:
                return self.generate_po_with_stockone_auth(
                    items, warehouse, supplier_name, supplier_reference,
                    po_reference, po_delivery_date, po_type, ship_to
                )
                
        except Exception as e:
            logger.error(f"Failed to generate PO from Streamlit data: {e}")
            raise


def create_po_from_selection(
    selected_items_df,
    warehouse: str = "up006_rbl_sul",
    supplier_name: str = "",
    supplier_reference: str = "",
    po_reference: str = "",
    po_delivery_date: str = "",
    po_type: str = "normal",
    ship_to: str = "",
    auth_method: str = "stockone"
) -> Dict[str, Any]:
    """
    Convenience function to create PO from selected items
    
    Args:
        selected_items_df: DataFrame with selected items
        warehouse: Warehouse code
        supplier_name: Supplier name
        supplier_reference: Supplier reference
        po_reference: Purchase Order reference number
        po_delivery_date: PO delivery date (format: DD/MM/YYYY)
        po_type: PO type - "normal" or "StockTransfer"
        ship_to: Shipping address
        auth_method: Authentication method
        
    Returns:
        Dict: PO creation response
    """
    po_generator = StockOnePOGenerator()
    return po_generator.generate_po_from_streamlit_data(
        selected_items_df, warehouse, supplier_name, supplier_reference,
        po_reference, po_delivery_date, po_type, ship_to, auth_method
    )


if __name__ == "__main__":
    # Test PO generation
    print("✅ StockOne PO Generator initialized")
    
    # Example test data
    test_items = [
        {
            "sku_code": "TEST001",
            "quantity": 100,
            "unit_cost": 10.50,
            "total_cost": 1050.0
        },
        {
            "sku_code": "TEST002", 
            "quantity": 50,
            "unit_cost": 25.00,
            "total_cost": 1250.0
        }
    ]
    
    po_generator = StockOnePOGenerator()
    
    try:
        # Test with StockOne auth
        print("Testing PO generation with StockOne auth...")
        # result = po_generator.generate_po_with_stockone_auth(
        #     test_items, 
        #     warehouse="up006_rbl_sul",
        #     supplier="Test Supplier",
        #     supplier_reference="PO-2025-001"
        # )
        # print(f"✅ PO generated successfully: {result}")
        
        print("PO generator ready for use")
    except Exception as e:
        print(f"⚠️ Test failed (expected if API endpoint is not available): {e}")
