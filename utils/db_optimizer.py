from django.db import models


class DatabaseIndexOptimizer:
    
    RECOMMENDED_INDEXES = {
        'order': [
            ('order_no', 'order_no_idx'),
            ('user', 'user_id_idx'),
            ('restaurant', 'restaurant_id_idx'),
            ('status', 'status_idx'),
            ('created_at', 'created_at_idx'),
            ('user', '-created_at', 'user_created_at_idx'),
            ('restaurant', '-created_at', 'restaurant_created_at_idx'),
            ('status', '-created_at', 'status_created_at_idx'),
            ('paid_at', 'paid_at_idx'),
        ],
        'orderitem': [
            ('order', 'orderitem_order_idx'),
            ('dish', 'orderitem_dish_idx'),
        ],
        'orderstatushistory': [
            ('order', 'order_history_order_idx'),
            ('-created_at', 'order_history_created_at_idx'),
        ],
        'user': [
            ('phone', 'user_phone_idx'),
            ('openid', 'user_openid_idx'),
            ('user_type', 'user_type_idx'),
            ('-created_at', 'user_created_at_idx'),
        ],
        'memberprofile': [
            ('user', 'member_profile_user_idx'),
            ('level', 'member_profile_level_idx'),
            ('-total_spent', 'member_profile_spent_idx'),
        ],
        'pointtransaction': [
            ('user', 'point_transaction_user_idx'),
            ('-created_at', 'point_transaction_created_at_idx'),
            ('order_no', 'point_transaction_order_idx'),
        ],
        'dish': [
            ('restaurant', 'dish_restaurant_idx'),
            ('category', 'dish_category_idx'),
            ('is_active', 'dish_active_idx'),
            ('-sales_count', 'dish_sales_idx'),
            ('name', 'dish_name_idx'),
        ],
        'restaurant': [
            ('owner', 'restaurant_owner_idx'),
            ('is_active', 'restaurant_active_idx'),
            ('-rating', 'restaurant_rating_idx'),
            ('-order_count', 'restaurant_order_count_idx'),
        ],
        'payment': [
            ('order', 'payment_order_idx'),
            ('user', 'payment_user_idx'),
            ('status', 'payment_status_idx'),
            ('-created_at', 'payment_created_at_idx'),
            ('payment_no', 'payment_no_idx'),
        ],
        'usercoupon': [
            ('user', 'user_coupon_user_idx'),
            ('coupon', 'user_coupon_coupon_idx'),
            ('status', 'user_coupon_status_idx'),
            ('valid_to', 'user_coupon_valid_idx'),
        ],
        'notification': [
            ('user', 'notification_user_idx'),
            ('is_read', 'notification_read_idx'),
            ('-created_at', 'notification_created_at_idx'),
        ],
        'deliverytracking': [
            ('order', 'delivery_tracking_order_idx'),
            ('delivery_person', 'delivery_tracking_person_idx'),
        ],
        'groupparticipant': [
            ('group_buy', 'group_participant_group_idx'),
            ('user', 'group_participant_user_idx'),
        ],
    }
    
    @staticmethod
    def get_indexes_for_model(model_name: str) -> list:
        return DatabaseIndexOptimizer.RECOMMENDED_INDEXES.get(model_name.lower(), [])
    
    @staticmethod
    def generate_create_index_sql(table_name: str, columns: list, index_name: str,
                                   unique: bool = False, concurrently: bool = True) -> str:
        column_str = ', '.join(
            f'"{col[1:]}" DESC' if col.startswith('-') else f'"{col}"'
            for col in columns
        )
        unique_str = 'UNIQUE' if unique else ''
        concurrently_str = 'CONCURRENTLY' if concurrently else ''
        return (
            f'CREATE {unique_str} INDEX {concurrently_str} IF NOT EXISTS "{index_name}" '
            f'ON "{table_name}" ({column_str});'
        )
    
    @staticmethod
    def generate_all_index_sql() -> str:
        sql_statements = []
        sql_statements.append('-- 数据库索引优化脚本')
        sql_statements.append('-- 注意: CONCURRENTLY 选项需要在事务外执行')
        sql_statements.append('')
        
        for model_name, indexes in DatabaseIndexOptimizer.RECOMMENDED_INDEXES.items():
            sql_statements.append(f'-- {model_name} 表索引')
            for idx_info in indexes:
                if len(idx_info) == 2:
                    columns, index_name = idx_info
                    columns = [columns] if isinstance(columns, str) else columns
                elif len(idx_info) == 3:
                    col1, col2, index_name = idx_info
                    columns = [col1, col2]
                else:
                    continue
                
                table_name = model_name.lower()
                if model_name == 'order':
                    table_name = 'order_order'
                elif model_name == 'orderitem':
                    table_name = 'order_orderitem'
                elif model_name == 'orderstatushistory':
                    table_name = 'order_orderstatushistory'
                elif model_name == 'memberprofile':
                    table_name = 'user_memberprofile'
                elif model_name == 'pointtransaction':
                    table_name = 'user_pointtransaction'
                elif model_name == 'usercoupon':
                    table_name = 'marketing_usercoupon'
                elif model_name == 'deliverytracking':
                    table_name = 'order_deliverytracking'
                elif model_name == 'groupparticipant':
                    table_name = 'order_groupparticipant'
                else:
                    table_name = f'{model_name.lower()}_{model_name.lower()}'
                
                sql = DatabaseIndexOptimizer.generate_create_index_sql(
                    table_name, columns, index_name
                )
                sql_statements.append(sql)
            
            sql_statements.append('')
        
        return '\n'.join(sql_statements)
