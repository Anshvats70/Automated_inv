"""
StockOne Inventory Synchronization Module
Syncs inventory data from StockOne API to local database
"""
import logging
from typing import Dict, List, Optional
from sqlalchemy import text, create_engine
from sqlalchemy.orm import Session
from stockone_auth import StockOneClient
from db_config import get_engine

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('stockone_inventory')


class StockOneInventorySync:
    """Handles inventory synchronization from StockOne API"""
    
    def __init__(self, db_engine=None):
        """
        Initialize inventory sync
        
        Args:
            db_engine: SQLAlchemy engine (uses default from db_config if None)
        """
        self.stockone_client = StockOneClient()
        self.engine = db_engine or get_engine()
    
    def get_inventory(self, user_id: int) -> None:
        """
        Fetch inventory from StockOne and store in inventory table
        
        Args:
            user_id: The sorting hub user ID
            
        This function:
        1. Gets stockone_code from sorting_hub table
        2. Paginates through StockOne inventory API
        3. Stores inventory data in inventory table with current timestamp
        """
        try:
            logger.info(f"Starting inventory sync for user_id: {user_id}")
            
            with Session(self.engine) as session:
                # Get sorting hub and stockone_code
                sorting_hub = session.execute(
                    text("SELECT stockone_code FROM shorting_hubs WHERE user_id = :user_id"),
                    {"user_id": user_id}
                ).fetchone()
                
                if not sorting_hub or not sorting_hub.stockone_code:
                    logger.warning(f"No stockone code found for user_id: {user_id}")
                    return
                
                stockone_code = sorting_hub.stockone_code
                logger.info(f"Stockone code: {stockone_code}")
                
                # Note: We'll use UPSERT instead of DELETE to preserve existing data
                # and only update records that exist, or insert new ones
                
                # Fetch inventory from StockOne API with pagination
                inventory_items = []
                pagenum = 1
                
                while True:
                    logger.info(f"Fetching page {pagenum} from StockOne API...")
                    
                    try:
                        response = self.stockone_client.call_api(
                            method='GET',
                            endpoint='api/v1/inventory/inventory_callback/',
                            params={
                                'zone_type': 'Sellable',
                                'pagenum': pagenum,
                                'limit': 100
                            },
                            headers={
                                'warehouse': stockone_code
                            }
                        )
                        
                        # Extract items from response
                        items = response.get('data', [])
                        logger.info(f"Items count on page {pagenum}: {len(items)}")
                        
                        if not items:
                            break
                        
                        # Process items and prepare for inventory table
                        for item in items:
                            sku_code = item.get('sku_code', '')
                            available_qty = item.get('available_quantity', 0)
                            cycle_stock_qty = item.get('cycle_stock_quantity', 0)
                            open_order_qty = item.get('open_order_quantity', 0)
                            
                            # Calculate on_hand (available quantity minus cycle stock)
                            on_hand = max(available_qty - cycle_stock_qty, 0)
                            # in_transit is the open order quantity
                            in_transit = max(open_order_qty, 0)
                            
                            inventory_items.append({
                                'as_of_ts': 'NOW()',  # Current timestamp
                                'store_id': user_id,
                                'sku_id': sku_code,
                                'on_hand': on_hand,
                                'in_transit': in_transit
                            })
                        
                        logger.info(f"Total inventory items collected: {len(inventory_items)}")
                        pagenum += 1
                        
                    except Exception as e:
                        logger.error(f"Error fetching page {pagenum}: {e}")
                        break
                
                # Upsert inventory data in chunks (check if exists, then UPDATE or INSERT)
                chunk_size = 100
                for i in range(0, len(inventory_items), chunk_size):
                    chunk = inventory_items[i:i + chunk_size]
                    
                    # Process each item in the chunk
                    for item in chunk:
                        # Check if record exists
                        existing = session.execute(text("""
                            SELECT id FROM inventory 
                            WHERE store_id = :store_id AND sku_id = :sku_id
                        """), {
                            'store_id': item['store_id'],
                            'sku_id': item['sku_id']
                        }).fetchone()
                        
                        if existing:
                            # Update existing record
                            update_sql = text("""
                                UPDATE inventory SET 
                                    as_of_ts = NOW(),
                                    on_hand = :on_hand,
                                    in_transit = :in_transit,
                                    updated_at = NOW()
                                WHERE store_id = :store_id AND sku_id = :sku_id
                            """)
                            session.execute(update_sql, {
                                'store_id': item['store_id'],
                                'sku_id': item['sku_id'],
                                'on_hand': item['on_hand'],
                                'in_transit': item['in_transit']
                            })
                        else:
                            # Insert new record
                            insert_sql = text("""
                                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                                VALUES (NOW(), :store_id, :sku_id, :on_hand, :in_transit, NOW(), NOW())
                            """)
                            session.execute(insert_sql, {
                                'store_id': item['store_id'],
                                'sku_id': item['sku_id'],
                                'on_hand': item['on_hand'],
                                'in_transit': item['in_transit']
                            })
                    
                    session.commit()
                    logger.info(f"Processed {len(chunk)} inventory records (updated existing or inserted new)")
                
                logger.info(f"Inventory sync complete for user_id: {user_id}, total SKUs: {len(inventory_items)}")
                
        except Exception as e:
            logger.error(f"Inventory sync failed for user_id: {user_id}, error: {e}")
            raise
    
    def get_warehouse_code(self, sorting_hub_id: int) -> Optional[str]:
        """
        Get stockone warehouse code for a sorting hub
        
        Args:
            sorting_hub_id: The sorting hub ID
            
        Returns:
            str: Stockone warehouse code or None if not found
        """
        with Session(self.engine) as session:
            result = session.execute(
                text("SELECT stockone_code FROM shorting_hubs WHERE user_id = :id"),
                {"id": sorting_hub_id}
            ).fetchone()
            
            return result.stockone_code if result else None
    
    def sync_elastic(self, sorting_hub_id: int) -> None:
        """
        Trigger elastic search sync (async call)
        
        Args:
            sorting_hub_id: The sorting hub ID
        """
        try:
            # This would be an async call to your elastic search API
            # Example implementation:
            import requests
            requests.post(
                'http://elastic.rozana.in/api/v1/pre-elastic-search/send-is-elastic',
                json={'sorting_hub_id': sorting_hub_id},
                headers={'Accept': 'application/json'},
                timeout=1  # Short timeout for async
            )
            logger.info(f"Triggered elastic sync for sorting_hub_id: {sorting_hub_id}")
        except Exception as e:
            logger.error(f"Failed to trigger elastic sync: {e}")


def sync_inventory_for_user(user_id: int) -> None:
    """
    Convenience function to sync inventory for a single user
    
    Args:
        user_id: The sorting hub user ID
    """
    sync = StockOneInventorySync()
    sync.get_inventory(user_id)


if __name__ == "__main__":
    import sys
    
    # Example usage
    if len(sys.argv) > 1:
        user_id = int(sys.argv[1])
        print(f"Starting inventory sync for user_id: {user_id}")
        sync_inventory_for_user(user_id)
        print(f"✅ Inventory sync completed for user_id: {user_id}")
    else:
        print("Usage: python stockone_inventory_sync.py <user_id>")
        print("Example: python stockone_inventory_sync.py 123")

