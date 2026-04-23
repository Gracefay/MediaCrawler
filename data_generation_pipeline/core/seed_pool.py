# Seed Pool Management
import random
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
from .schema import IntentLabel, TurnData, ConversationData

class SeedPool:
    def __init__(self):
        self.seeds: Dict[IntentLabel, List[TurnData]] = defaultdict(list)
        self.conversations: List[ConversationData] = []
    
    def add_seed(self, turn_data: TurnData):
        """Add a single-turn seed sample"""
        self.seeds[turn_data.label].append(turn_data)
    
    def add_seeds(self, turn_data_list: List[TurnData]):
        """Add multiple seed samples"""
        for data in turn_data_list:
            self.add_seed(data)
    
    def get_seeds_by_intent(self, intent: IntentLabel, count: Optional[int] = None) -> List[TurnData]:
        """Get seeds for a specific intent"""
        seeds = self.seeds.get(intent, [])
        if count is not None:
            return random.sample(seeds, min(count, len(seeds)))
        return seeds
    
    def get_all_seeds(self) -> List[TurnData]:
        """Get all seeds"""
        all_seeds = []
        for seeds in self.seeds.values():
            all_seeds.extend(seeds)
        return all_seeds
    
    def sample_weighted(self, weights: Dict[IntentLabel, float], total_count: int) -> List[TurnData]:
        """Sample seeds with weighted distribution"""
        result = []
        total_weight = sum(weights.values())
        
        for intent, weight in weights.items():
            intent_count = int((weight / total_weight) * total_count)
            seeds = self.get_seeds_by_intent(intent, intent_count)
            result.extend(seeds)
        
        # Fill remaining if any
        remaining = total_count - len(result)
        if remaining > 0:
            all_seeds = self.get_all_seeds()
            additional = random.sample(all_seeds, min(remaining, len(all_seeds)))
            result.extend(additional)
        
        return result
    
    def create_conversation(self, history: List[Tuple[str, str]], carType: Optional[str] = None) -> ConversationData:
        """Create a multi-turn conversation from history"""
        # Format labels with <label> tags if not already present
        formatted_history = []
        for query, label in history:
            if not label.startswith("<label>"):
                label = f"<label>{label}</label>"
            formatted_history.append([query, label])
        
        conv = ConversationData(
            qaId="",
            history=formatted_history,
            carType=carType
        )
        self.conversations.append(conv)
        return conv
    
    def get_statistics(self) -> Dict:
        """Get pool statistics"""
        stats = {
            'single_turn': {intent.value: len(seeds) for intent, seeds in self.seeds.items()},
            'multi_turn': len(self.conversations),
            'total_single': sum(len(s) for s in self.seeds.values()),
            'total_multi_turns': sum(len(c.history) for c in self.conversations)
        }
        return stats
