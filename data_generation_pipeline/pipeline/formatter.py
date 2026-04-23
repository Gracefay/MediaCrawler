# Data Formatter
import hashlib
import uuid
from typing import Dict, List, Optional
from ..core.schema import TurnData, ConversationData, IntentLabel

class DataFormatter:
    """Format data for output with strict compliance"""
    
    def __init__(self):
        pass
    
    def turn_to_conversation(self, turn: TurnData) -> Dict:
        """Convert single TurnData to conversation format"""
        label_str = f"<label>{turn.label.value}</label>"
        
        # Generate qaId
        qa_id = self._generate_qaid(turn.query, turn.label.value)
        
        # Handle CarQA carType extraction
        car_type = self._extract_car_type(turn.query) if turn.label == IntentLabel.CarQA else None
        
        return {
            "qaId": qa_id,
            "history": [[turn.query, label_str]],
            "carType": car_type
        }
    
    def format_conversation(self, conv: ConversationData) -> Dict:
        """Format ConversationData for output"""
        # Ensure qaId exists
        qa_id = conv.qaId if conv.qaId else str(uuid.uuid4())
        
        # Validate and format history
        formatted_history = []
        for query, label in conv.history:
            # Ensure label has <label> tags
            if not label.startswith("<label>"):
                # Extract intent name and wrap
                clean_label = label.replace("<label>", "").replace("</label>", "")
                try:
                    intent = IntentLabel(clean_label)
                    label = f"<label>{intent.value}</label>"
                except ValueError:
                    label = "<label>Refuse</label>"
            
            formatted_history.append([query, label])
        
        # Handle CarQA carType extraction (from last turn if CarQA)
        car_type = conv.carType
        if formatted_history:
            last_label = formatted_history[-1][1]
            if "CarQA" in last_label:
                last_query = formatted_history[-1][0]
                extracted = self._extract_car_type(last_query)
                if extracted:
                    car_type = extracted
        
        return {
            "qaId": qa_id,
            "history": formatted_history,
            "carType": car_type
        }
    
    def _generate_qaid(self, *args) -> str:
        """Generate unique qaId from content"""
        content = "|".join(str(a) for a in args)
        hash_obj = hashlib.md5(content.encode('utf-8'))
        return hash_obj.hexdigest()[:16]
    
    def _extract_car_type(self, query: str) -> Optional[str]:
        """Extract car type/model from CarQA query"""
        # Common BYD car models
        car_models = [
            "汉", "唐", "宋", "元", "秦", "海豹", "海豚", "护卫舰",
            "驱逐舰", "e2", "e3", "秦 PLUS", "宋 PLUS", "唐 DM", "汉 EV",
            "海狮", "海鸥", "腾势", "仰望", "方程豹"
        ]
        
        for model in car_models:
            if model in query:
                return model
        
        # Check for generic references
        if any(word in query for word in ["这车", "这款车", "咱们车", "咱车"]):
            return "current_vehicle"
        
        return None
    
    def apply_response_format(self, item: Dict, task_type: str = "classification") -> str:
        """
        Apply the response format based on classification rules.
        
        Rules:
        - CarControl, Navigation, Music, Refuse: Only output label
        - CarQA: Label + rewritten query + <carType>
        - ChatQA, Other: Label + direct answer
        """
        if not item.get('history'):
            return ""
        
        last_turn = item['history'][-1]
        label = last_turn[1]
        query = last_turn[0]
        
        # Extract intent from label
        intent = label.replace("<label>", "").replace("</label>", "")
        
        if intent in ["CarControl", "Navigation", "Music", "Refuse"]:
            # Only output label
            return label
        
        elif intent == "CarQA":
            # Output label + rewritten query + carType
            car_type = item.get('carType')
            if car_type:
                car_type_tag = f"<carType>{car_type}</carType>"
            else:
                car_type_tag = "<carType>unknown</carType>"
            
            # Simple rewrite (in production, use LLM for proper context inheritance)
            rewritten_query = self._rewrite_carqa_query(query, item['history'])
            
            return f"{label}\n{rewritten_query}\n{car_type_tag}"
        
        elif intent in ["ChatQA", "Other"]:
            # Output label + direct answer (placeholder)
            answer = self._generate_answer_placeholder(intent, query)
            return f"{label}\n{answer}"
        
        return label
    
    def _rewrite_carqa_query(self, query: str, history: List[List[str]]) -> str:
        """Rewrite CarQA query with context inheritance and pronoun resolution"""
        # Simple implementation - in production use coreference resolution
        rewritten = query
        
        # Replace pronouns with actual entities from history
        pronouns = ["它", "这个", "这款", "那车"]
        for prev_query, prev_label in reversed(history[:-1]):
            if "CarQA" in prev_label or "CarControl" in prev_label:
                # Try to extract car model from previous turns
                car_type = self._extract_car_type(prev_query)
                if car_type:
                    for pronoun in pronouns:
                        if pronoun in rewritten:
                            rewritten = rewritten.replace(pronoun, car_type)
                    break
        
        return rewritten
    
    def _generate_answer_placeholder(self, intent: str, query: str) -> str:
        """Generate placeholder answer for ChatQA/Other"""
        # In production, this would call an LLM or knowledge base
        return "[Answer would be generated by downstream model]"
