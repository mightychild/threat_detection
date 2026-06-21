
"""
AI Detection Engine
Uses Isolation Forest for unsupervised anomaly detection.
"""
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import joblib
import os
import json


class InsiderThreatDetector:
    """AI-powered insider threat detection using Isolation Forest."""
    
    def __init__(self, model_path='models/isolation_forest.pkl', contamination=0.05):
        self.model_path = model_path
        self.contamination = contamination
        self.model = None
        self.scaler = StandardScaler()
        self.feature_columns = None
        
        # Try to load existing model
        if os.path.exists(model_path):
            self.load_model()
    
    def train(self, features_df):
        """
        Train the Isolation Forest model on historical data.
        """
        from utils.feature_engineering import prepare_features_for_prediction
        
        # Prepare features
        X = prepare_features_for_prediction(features_df)
        self.feature_columns = X.columns.tolist()
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        # Train model
        self.model = IsolationForest(
            contamination=self.contamination,
            random_state=42,
            n_estimators=100,
            max_samples='auto'
        )
        self.model.fit(X_scaled)
        
        # Save model
        self.save_model()
        
        # Get anomaly scores for training data
        anomaly_scores = self.model.decision_function(X_scaled)
        predictions = self.model.predict(X_scaled)
        
        num_anomalies = (predictions == -1).sum()
        
        return {
            'status': 'success',
            'samples_trained': len(X),
            'anomalies_detected': int(num_anomalies),
            'contamination_rate': self.contamination,
            'feature_count': len(self.feature_columns),
            'features': self.feature_columns
        }
    
    def predict(self, features_df):
        """
        Detect anomalies in new data.
        Returns risk scores and explanations.
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")
        
        from utils.feature_engineering import prepare_features_for_prediction
        
        # Prepare features
        X = prepare_features_for_prediction(features_df, self.feature_columns)
        
        # Scale and predict
        X_scaled = self.scaler.transform(X)
        
        # Get anomaly scores (lower = more anomalous)
        raw_scores = self.model.decision_function(X_scaled)
        predictions = self.model.predict(X_scaled)  # -1 = anomaly, 1 = normal
        
        # Convert to risk scores (0-100, higher = more risky)
        risk_scores = self._convert_to_risk_scores(raw_scores)
        
        # Generate explanations for anomalies
        results = []
        for i in range(len(features_df)):
            is_anomaly = predictions[i] == -1
            risk_score = risk_scores[i]
            
            explanation = {}
            if is_anomaly or risk_score > 50:
                explanation = self._generate_explanation(
                    features_df.iloc[i], 
                    X.iloc[i],
                    is_anomaly
                )
            
            results.append({
                'is_anomaly': is_anomaly,
                'risk_score': risk_score,
                'raw_score': raw_scores[i],
                'explanation': explanation
            })
        
        return results
    
    def _convert_to_risk_scores(self, raw_scores):
        """Convert Isolation Forest scores to 0-100 risk scale."""
        # Normalize scores to 0-100 (higher = more risky)
        min_score = min(raw_scores)
        max_score = max(raw_scores)
        
        if max_score == min_score:
            return [50.0] * len(raw_scores)
        
        # Invert because lower decision_function = more anomalous
        normalized = [(s - min_score) / (max_score - min_score) for s in raw_scores]
        return [(1 - n) * 100 for n in normalized]
    
    def _generate_explanation(self, original_row, feature_row, is_anomaly):
        """Generate human-readable explanation for anomaly."""
        reasons = []
        
        # After-hours activity
        if feature_row.get('after_hours_activities', 0) > 0:
            count = int(feature_row['after_hours_activities'])
            reasons.append(f"Performed {count} activit{'ies' if count > 1 else 'y'} outside normal working hours")
        
        if feature_row.get('after_hours_ratio', 0) > 0.3:
            reasons.append(f"High ratio of after-hours activity ({feature_row['after_hours_ratio']:.0%})")
        
        # Sensitive files
        if feature_row.get('sensitive_file_count', 0) > 0:
            count = int(feature_row['sensitive_file_count'])
            reasons.append(f"Accessed {count} sensitive file(s)")
        
        # Multiple departments
        if feature_row.get('unique_departments', 0) > 2:
            reasons.append(f"Accessed files across {int(feature_row['unique_departments'])} different departments")
        
        # High volume
        if feature_row.get('file_access_count', 0) > 50:
            reasons.append(f"Unusually high file access count ({int(feature_row['file_access_count'])} files)")
        
        # USB usage
        if feature_row.get('usb_count', 0) > 0:
            count = int(feature_row['usb_count'])
            reasons.append(f"Connected USB device(s) {count} time(s)")
        
        # Unusual hours
        if feature_row.get('first_activity_hour', 9) < 6 or feature_row.get('last_activity_hour', 17) > 22:
            reasons.append("Activity detected during unusual hours")
        
        return {
            'reasons': reasons if reasons else ["Deviated from normal behavior pattern"],
            'risk_level': 'HIGH' if is_anomaly else 'MEDIUM'
        }
    
    def save_model(self):
        """Save trained model to disk."""
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'feature_columns': self.feature_columns
        }
        joblib.dump(model_data, self.model_path)
    
    def load_model(self):
        """Load trained model from disk."""
        model_data = joblib.load(self.model_path)
        self.model = model_data['model']
        self.scaler = model_data['scaler']
        self.feature_columns = model_data['feature_columns']


# Global detector instance
detector = InsiderThreatDetector()
