"""
Example Streamlit app integration with StockOne inventory sync
Add this to your existing Streamlit app or use as reference
"""
import streamlit as st
import pandas as pd
from datetime import datetime
from stockone_inventory_sync import StockOneInventorySync, sync_inventory_for_user
from stockone_auth import StockOneClient

# Page config
st.set_page_config(page_title="StockOne Inventory Sync", layout="wide")

st.title("🔄 StockOne Inventory Synchronization")

# Sidebar configuration
with st.sidebar:
    st.header("Configuration")
    user_id = st.number_input("Sorting Hub User ID", min_value=1, value=123, step=1)
    
    st.divider()
    
    # Connection status
    st.subheader("Connection Status")
    try:
        client = StockOneClient()
        st.success("✅ StockOne API Connected")
        st.caption(f"Token: {client._access_token[:20]}...")
    except Exception as e:
        st.error(f"❌ Connection Failed: {e}")

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("Inventory Synchronization")
    st.write("Sync inventory data from StockOne API to local database")
    
    # Sync button
    if st.button("🔄 Sync Inventory Now", type="primary", use_container_width=True):
        with st.spinner(f"Syncing inventory for user {user_id}..."):
            try:
                # Initialize sync
                sync = StockOneInventorySync()
                
                # Get warehouse code
                warehouse_code = sync.get_warehouse_code(user_id)
                
                if not warehouse_code:
                    st.error(f"❌ No warehouse code found for user_id: {user_id}")
                    st.info("Please check the shorting_hubs table in your database")
                else:
                    st.info(f"Warehouse Code: {warehouse_code}")
                    
                    # Perform sync
                    start_time = datetime.now()
                    sync.get_inventory(user_id)
                    end_time = datetime.now()
                    duration = (end_time - start_time).total_seconds()
                    
                    # Success message
                    st.success(f"✅ Inventory sync completed successfully!")
                    st.metric("Sync Duration", f"{duration:.2f}s")
                    
                    # Show sync info
                    st.info(f"""
                    **Sync Details:**
                    - User ID: {user_id}
                    - Warehouse: {warehouse_code}
                    - Completed at: {end_time.strftime('%Y-%m-%d %H:%M:%S')}
                    """)
                    
            except Exception as e:
                st.error(f"❌ Sync failed: {e}")
                with st.expander("Error Details"):
                    st.code(str(e))

with col2:
    st.subheader("Sync History")
    # You can store sync history in session state or database
    if 'sync_history' not in st.session_state:
        st.session_state.sync_history = []
    
    if st.session_state.sync_history:
        for item in st.session_state.sync_history[-5:]:
            st.text(item)
    else:
        st.caption("No sync history yet")

st.divider()

# Information section
with st.expander("ℹ️ How it works"):
    st.markdown("""
    ### Inventory Sync Process
    
    1. **Authentication**: Connects to StockOne API using OAuth2
    2. **Warehouse Lookup**: Gets stockone_code from database
    3. **Product Mapping**: Loads combo products and freebies
    4. **API Fetch**: Paginates through StockOne inventory (100 items/page)
    5. **Database Update**: Bulk updates in chunks of 50 items
    6. **Stock Calculation**: Recalculates final_products stock
    
    ### What gets updated
    
    - **combo_products**: quantity, open_order_quantity, cycle_stock_quantity
    - **freebies_products**: available_qty
    - **final_products**: stock (calculated from combo quantities)
    
    ### Data Source
    
    - API: `https://rzn1-be.stockone.com/`
    - Endpoint: `/api/v1/inventory/inventory_callback/`
    - Filter: `zone_type=Sellable`
    """)

# Advanced options
with st.expander("🔧 Advanced Options"):
    st.subheader("Manual API Test")
    
    warehouse_code_input = st.text_input("Warehouse Code", "")
    page_num = st.number_input("Page Number", min_value=1, value=1)
    limit = st.number_input("Items per page", min_value=1, max_value=100, value=10)
    
    if st.button("Test API Call"):
        if warehouse_code_input:
            with st.spinner("Calling StockOne API..."):
                try:
                    client = StockOneClient()
                    response = client.call_api(
                        method='GET',
                        endpoint='api/v1/inventory/inventory_callback/',
                        params={
                            'zone_type': 'Sellable',
                            'pagenum': page_num,
                            'limit': limit
                        },
                        headers={'warehouse': warehouse_code_input}
                    )
                    
                    items = response.get('data', [])
                    st.success(f"✅ Retrieved {len(items)} items")
                    
                    if items:
                        # Convert to DataFrame for display
                        df = pd.DataFrame(items)
                        st.dataframe(df, use_container_width=True)
                    else:
                        st.info("No items found")
                        
                except Exception as e:
                    st.error(f"❌ API call failed: {e}")
        else:
            st.warning("Please enter a warehouse code")

# Footer
st.divider()
st.caption("StockOne Inventory Integration | Powered by Python + Streamlit")

