# Colloquial Augmentation
from typing import List, Optional
import random
import re
from ...core.schema import TurnData, ConversationData

class ColloquialAugmenter:
    """
    Add colloquial expressions to make queries more natural and spoken-like.
    Techniques:
    - Add modal particles (啊，呢，吧，嘛)
    - Add filler words (那个，就是，嗯)
    - Sentence structure variations
    - Dialect/informal expressions
    """
    
    def __init__(self):
        self.modal_particles = ["啊", "呢", "吧", "嘛", "呀", "哦", "哎", "呗"]
        self.fillers = ["那个", "就是", "嗯", "呃", "这个", "然后"]
        self.informal_prefixes = ["帮我", "给我", "麻烦", "能不能", "我想"]
        self.informal_suffixes = ["一下", "呗", "好不好", "行不行", "可以吗"]
        
        # Common formal->informal mappings
        self.formal_to_informal = {
            "请": ["帮我", "给我", "麻烦"],
            "需要": ["想要", "想"],
            "希望": ["想", "能不能"],
            "开启": ["打开", "开一下"],
            "关闭": ["关掉", "关上", "关了"],
            "调节": ["调一下", "调整"],
            "播放": ["放", "来一首", "听听"],
            "导航": ["带我去", "去", "到"],
            "搜索": ["找一下", "查查", "看看有没有"],
        }
    
    def augment_query(self, query: str, intensity: float = 0.5) -> str:
        """
        Augment a single query with colloquial features.
        intensity: 0.0-1.0, higher means more colloquial modifications
        """
        if not query or len(query.strip()) < 2:
            return query
        
        result = query
        
        # 1. Add modal particle at the end (30% chance)
        if random.random() < 0.3 * intensity:
            particle = random.choice(self.modal_particles)
            if not result.endswith(tuple(self.modal_particles)):
                result = result + particle
        
        # 2. Add filler at the beginning (20% chance)
        if random.random() < 0.2 * intensity:
            filler = random.choice(self.fillers)
            if not result.startswith(tuple(self.fillers)):
                result = filler + "，" + result
        
        # 3. Replace formal words (40% chance)
        if random.random() < 0.4 * intensity:
            for formal, informals in self.formal_to_informal.items():
                if formal in result and random.random() < 0.5:
                    informal = random.choice(informals)
                    result = result.replace(formal, informal, 1)
                    break
        
        # 4. Add softening suffix (25% chance)
        if random.random() < 0.25 * intensity:
            suffix = random.choice(self.informal_suffixes)
            if not result.endswith(tuple(self.informal_suffixes)):
                # Add before any existing modal particle
                match = re.search(rf'([{"".join(self.modal_particles)}])+$', result)
                if match:
                    result = result[:match.start()] + suffix + match.group()
                else:
                    result = result + suffix
        
        # 5. Add prefix request (20% chance)
        if random.random() < 0.2 * intensity:
            prefix = random.choice(self.informal_prefixes)
            if not result.startswith(tuple(self.informal_prefixes)):
                result = prefix + result
        
        return result
    
    def augment_single_turn(self, turn_data: TurnData, intensity: float = 0.5) -> TurnData:
        """Augment a single-turn sample"""
        new_query = self.augment_query(turn_data.query, intensity)
        return TurnData(
            query=new_query,
            label=turn_data.label,
            carType=turn_data.carType
        )
    
    def augment_conversation(self, conv: ConversationData, 
                            intensity: float = 0.5) -> ConversationData:
        """Augment all queries in a conversation"""
        new_history = []
        for query, label in conv.history:
            new_query = self.augment_query(query, intensity)
            new_history.append([new_query, label])
        
        return ConversationData(
            qaId=conv.qaId,
            history=new_history,
            carType=conv.carType
        )
    
    def augment_batch(self, data_list: List, intensity: float = 0.5, 
                     ratio: float = 1.0) -> List:
        """
        Augment a batch of data.
        ratio: how many samples to augment (1.0 = all)
        Returns original + augmented samples
        """
        results = list(data_list)  # Keep originals
        augment_count = int(len(data_list) * ratio)
        
        for i in range(augment_count):
            sample = random.choice(data_list)
            if isinstance(sample, TurnData):
                augmented = self.augment_single_turn(sample, intensity)
            elif isinstance(sample, ConversationData):
                augmented = self.augment_conversation(sample, intensity)
            else:
                continue
            results.append(augmented)
        
        return results
