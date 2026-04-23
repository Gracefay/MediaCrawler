# Data Validator
import re
from typing import Dict, List, Any, Optional
from ..core.schema import IntentLabel

class DataValidator:
    """Validate output data for compliance"""
    
    def __init__(self):
        self.valid_intents = [label.value for label in IntentLabel]
        self.label_pattern = re.compile(r'<label>(\w+)</label>')
        self.car_type_pattern = re.compile(r'<carType>([^<]+)</carType>')
    
    def validate(self, item: Dict) -> bool:
        """
        Validate a single data item.
        Returns True if valid, False otherwise.
        """
        # Check required fields
        if not item.get('qaId'):
            return False
        
        if not item.get('history') or not isinstance(item['history'], list):
            return False
        
        # Validate each turn in history
        for turn in item['history']:
            if not isinstance(turn, list) or len(turn) != 2:
                return False
            
            query, label = turn
            
            # Query must be non-empty string
            if not isinstance(query, str) or not query.strip():
                # Allow empty queries only for Refuse label
                if "Refuse" not in label:
                    return False
            
            # Label must be properly formatted
            if not self.validate_label_format(label):
                return False
            
            # Label must be valid intent
            if not self.validate_intent(label):
                return False
        
        # Validate carType if present
        if item.get('carType') is not None:
            if not isinstance(item['carType'], str):
                return False
        
        return True
    
    def validate_label_format(self, label: str) -> bool:
        """Check if label has proper <label></label> format"""
        if not isinstance(label, str):
            return False
        
        match = self.label_pattern.match(label)
        if not match:
            return False
        
        return True
    
    def validate_intent(self, label: str) -> bool:
        """Check if label contains valid intent"""
        match = self.label_pattern.search(label)
        if not match:
            return False
        
        intent = match.group(1)
        return intent in self.valid_intents
    
    def validate_car_type(self, car_type: Optional[str]) -> bool:
        """Validate carType field"""
        if car_type is None:
            return True  # Optional field
        
        return isinstance(car_type, str) and len(car_type) > 0
    
    def get_validation_errors(self, item: Dict) -> List[str]:
        """Get detailed validation errors"""
        errors = []
        
        if not item.get('qaId'):
            errors.append("Missing qaId")
        
        if not item.get('history'):
            errors.append("Missing history")
            return errors
        
        for i, turn in enumerate(item['history']):
            if not isinstance(turn, list) or len(turn) != 2:
                errors.append(f"Turn {i}: Invalid format (expected [query, label])")
                continue
            
            query, label = turn
            
            if not isinstance(query, str):
                errors.append(f"Turn {i}: Query is not a string")
            
            if not isinstance(label, str):
                errors.append(f"Turn {i}: Label is not a string")
            elif not self.validate_label_format(label):
                errors.append(f"Turn {i}: Label format invalid: {label}")
            elif not self.validate_intent(label):
                errors.append(f"Turn {i}: Invalid intent in label: {label}")
        
        if item.get('carType') is not None and not self.validate_car_type(item['carType']):
            errors.append(f"Invalid carType: {item['carType']}")
        
        return errors
    
    def validate_batch(self, items: List[Dict]) -> Dict[str, Any]:
        """Validate a batch of items and return statistics"""
        total = len(items)
        valid_count = 0
        error_counts = {}
        
        for item in items:
            if self.validate(item):
                valid_count += 1
            else:
                errors = self.get_validation_errors(item)
                for error in errors:
                    # Categorize errors
                    category = error.split(":")[0] if ":" in error else "unknown"
                    error_counts[category] = error_counts.get(category, 0) + 1
        
        return {
            'total': total,
            'valid': valid_count,
            'invalid': total - valid_count,
            'validity_rate': valid_count / total if total > 0 else 0,
            'error_breakdown': error_counts
        }
