# Label Noise Injection
from typing import List, Optional, Dict
import random
from ...core.schema import TurnData, ConversationData, IntentLabel

class LabelNoiseInjector:
    """
    Inject small batch of label noise for robustness training.
    This simulates real-world labeling errors.
    
    Noise types:
    - Random label flip
    - Confusing intent swap (semantically similar intents)
    - Missing label tags
    """
    
    def __init__(self, noise_ratio: float = 0.05):
        self.noise_ratio = noise_ratio
        
        # Define confusing intent pairs (semantically similar)
        self.confusing_pairs = {
            IntentLabel.CarControl: [IntentLabel.Other, IntentLabel.ChatQA],
            IntentLabel.Navigation: [IntentLabel.CarQA, IntentLabel.Other],
            IntentLabel.Music: [IntentLabel.CarControl, IntentLabel.ChatQA],
            IntentLabel.CarQA: [IntentLabel.Navigation, IntentLabel.ChatQA],
            IntentLabel.ChatQA: [IntentLabel.CarQA, IntentLabel.Other],
            IntentLabel.Refuse: [IntentLabel.ChatQA],
            IntentLabel.Other: [IntentLabel.CarControl, IntentLabel.ChatQA],
        }
    
    def inject_noise(self, data_list: List) -> List:
        """
        Inject label noise into a batch of data.
        Returns the same list with some labels modified.
        """
        noise_count = max(1, int(len(data_list) * self.noise_ratio))
        indices_to_corrupt = random.sample(range(len(data_list)), min(noise_count, len(data_list)))
        
        result = []
        for i, sample in enumerate(data_list):
            if i in indices_to_corrupt:
                corrupted = self._corrupt_sample(sample)
                result.append(corrupted)
            else:
                result.append(sample)
        
        return result
    
    def _corrupt_sample(self, sample) -> object:
        """Corrupt a single sample's label"""
        noise_type = random.choice(["random_flip", "confusing_swap", "tag_remove"])
        
        if isinstance(sample, TurnData):
            return self._corrupt_turn(sample, noise_type)
        elif isinstance(sample, ConversationData):
            return self._corrupt_conversation(sample, noise_type)
        else:
            return sample
    
    def _corrupt_turn(self, turn: TurnData, noise_type: str) -> TurnData:
        """Corrupt a single-turn sample"""
        original_label = turn.label
        
        if noise_type == "random_flip":
            # Random label from all intents
            new_label = random.choice(list(IntentLabel))
        elif noise_type == "confusing_swap":
            # Swap with semantically similar intent
            candidates = self.confusing_pairs.get(original_label, list(IntentLabel))
            new_label = random.choice(candidates)
        elif noise_type == "tag_remove":
            # Keep semantics but remove/corrupt label format (simulated by keeping original)
            new_label = original_label
        else:
            new_label = original_label
        
        return TurnData(
            query=turn.query,
            label=new_label,
            carType=turn.carType
        )
    
    def _corrupt_conversation(self, conv: ConversationData, 
                             noise_type: str) -> ConversationData:
        """Corrupt a conversation sample"""
        if not conv.history:
            return conv
        
        # Corrupt last turn's label (most impactful for context modeling)
        new_history = list(conv.history)
        last_turn = new_history[-1]
        
        # Extract current label from formatted string
        current_label_str = last_turn[1]
        current_label = self._extract_label(current_label_str)
        
        if noise_type == "random_flip":
            new_label = random.choice(list(IntentLabel))
        elif noise_type == "confusing_swap":
            candidates = self.confusing_pairs.get(current_label, list(IntentLabel))
            new_label = random.choice(candidates)
        else:
            new_label = current_label
        
        new_label_str = f"<label>{new_label.value}</label>"
        new_history[-1] = [last_turn[0], new_label_str]
        
        return ConversationData(
            qaId=conv.qaId,
            history=new_history,
            carType=conv.carType
        )
    
    def _extract_label(self, label_str: str) -> IntentLabel:
        """Extract IntentLabel from formatted string like <label>Music</label>"""
        try:
            # Remove tags
            clean = label_str.replace("<label>", "").replace("</label>", "")
            return IntentLabel(clean)
        except ValueError:
            return IntentLabel.Refuse
    
    def create_noisy_batch(self, data_list: List, 
                          noise_ratio: Optional[float] = None) -> tuple:
        """
        Create a batch with specified noise ratio.
        Returns (clean_data, noisy_data) tuple for comparison.
        """
        if noise_ratio is not None:
            old_ratio = self.noise_ratio
            self.noise_ratio = noise_ratio
        
        import copy
        clean_data = copy.deepcopy(data_list)
        noisy_data = self.inject_noise(copy.deepcopy(data_list))
        
        if noise_ratio is not None:
            self.noise_ratio = old_ratio
        
        return clean_data, noisy_data
