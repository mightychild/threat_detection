
"""
Feature Engineering Module
Extracts behavioral features from raw activity logs for ML model.
"""
import pandas as pd
from datetime import datetime, time


def extract_features(logs_df):
    """
    Convert raw activity logs into user-day feature vectors.
    
    Input: DataFrame with columns [user_id, activity_type, timestamp, details]
    Output: DataFrame with engineered features per user per day
    """
    if logs_df.empty:
        return pd.DataFrame()
    
    # Ensure timestamp is datetime
    logs_df['timestamp'] = pd.to_datetime(logs_df['timestamp'])
    logs_df['date'] = logs_df['timestamp'].dt.date
    
    # Define after-hours (8 PM - 6 AM)
    def is_after_hours(ts):
        t = ts.time()
        return 1 if (t >= time(20, 0) or t <= time(6, 0)) else 0
    
    logs_df['after_hours'] = logs_df['timestamp'].apply(is_after_hours)
    
    # Initialize features dictionary
    features_list = []
    
    for (user_id, date), group in logs_df.groupby(['user_id', 'date']):
        features = {
            'user_id': user_id,
            'date': date,
            # Count-based features
            'total_activities': len(group),
            'logon_count': len(group[group['activity_type'] == 'logon']),
            'file_access_count': len(group[group['activity_type'] == 'file_access']),
            'email_count': len(group[group['activity_type'] == 'email']),
            'usb_count': len(group[group['activity_type'] == 'usb']),
            'http_count': len(group[group['activity_type'] == 'http']),
            # After-hours features
            'after_hours_activities': group['after_hours'].sum(),
            'after_hours_ratio': group['after_hours'].mean() if len(group) > 0 else 0,
            # Unique resources
            'unique_files_accessed': 0,
            'unique_departments': 0,
            'sensitive_file_count': 0,
            # Time span
            'active_hours': 0,
            'first_activity_hour': group['timestamp'].min().hour if len(group) > 0 else 0,
            'last_activity_hour': group['timestamp'].max().hour if len(group) > 0 else 0,
        }
        
        # Parse details for file access patterns
        file_group = group[group['activity_type'] == 'file_access']
        if len(file_group) > 0:
            files = set()
            departments = set()
            sensitive_count = 0
            sensitive_keywords = ['salary', 'bank', 'finance', 'confidential', 'secret', 'passport', 
                                  'ssn', 'credit', 'budget', 'revenue', 'payroll', 'bonus']
            
            for _, row in file_group.iterrows():
                if pd.notna(row['details']):
                    details = row['details']
                    # Try to extract file path
                    if 'file' in str(details):
                        try:
                            import json
                            d = json.loads(details) if isinstance(details, str) else details
                            filepath = d.get('file', '')
                            files.add(filepath)
                            
                            # Extract department from path (e.g., /finance/... or /hr/...)
                            parts = filepath.strip('/').split('/')
                            if len(parts) > 0:
                                departments.add(parts[0])
                            
                            # Check for sensitive files
                            for keyword in sensitive_keywords:
                                if keyword.lower() in filepath.lower():
                                    sensitive_count += 1
                                    break
                        except:
                            pass
            
            features['unique_files_accessed'] = len(files)
            features['unique_departments'] = len(departments)
            features['sensitive_file_count'] = sensitive_count
        
        # Calculate active hours span
        if len(group) > 1:
            time_span = (group['timestamp'].max() - group['timestamp'].min()).total_seconds() / 3600
            features['active_hours'] = min(time_span, 24)
        
        features_list.append(features)
    
    return pd.DataFrame(features_list)


def prepare_features_for_prediction(features_df, training_columns=None):
    """
    Prepare features for model prediction.
    Ensures all required columns exist.
    """
    numeric_columns = [
        'total_activities', 'logon_count', 'file_access_count', 'email_count',
        'usb_count', 'http_count', 'after_hours_activities', 'after_hours_ratio',
        'unique_files_accessed', 'unique_departments', 'sensitive_file_count',
        'active_hours', 'first_activity_hour', 'last_activity_hour'
    ]
    
    for col in numeric_columns:
        if col not in features_df.columns:
            features_df[col] = 0
    
    features_df = features_df[numeric_columns].fillna(0)
    
    if training_columns:
        for col in training_columns:
            if col not in features_df.columns:
                features_df[col] = 0
        features_df = features_df[training_columns]
    
    return features_df
