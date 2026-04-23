# Semantic Perturbation
from typing import List, Optional, Tuple
import random
import re
from ...core.schema import TurnData, ConversationData, IntentLabel

class SemanticPerturber:
    """
    Apply semantic perturbations while preserving the original label.
    Techniques:
    - Slot value substitution
    - Word order variation
    - Synonym replacement
    - Sentence restructuring
    - Add/remove modifiers
    """
    
    def __init__(self):
        # Synonym mappings for common car-related terms
        self.synonyms = {
            "打开": ["开启", "开", "启动", "调到"],
            "关闭": ["关掉", "关上", "停了", "取消"],
            "调大": ["加大", "增强", "提高", "升高"],
            "调小": ["减小", "降低", "减弱", "调低"],
            "空调": ["冷气", "暖风", "温度", "climate"],
            "音乐": ["歌曲", "歌", "曲子", "music"],
            "导航": ["地图", "路线", "GPS", "navigation"],
            "车窗": ["窗户", ["玻璃", "window"]],
            "座椅": ["座位", "椅子", "seat"],
            "音量": ["声音", "响度", "volume"],
            "温度": ["气温", "冷暖", "temperature"],
            "最大": ["最高", "最强", "顶格"],
            "最小": ["最低", ["最弱", "最小档"]],
        }
        
        # Slot value variations
        self.slot_variations = {
            "前排": ["驾驶位", "主驾", "前面", "第一排"],
            "后排": ["后座", "后面", "第二排", "中排"],
            "全部": ["所有", "整车", "全都", "每个"],
            "一档": ["一挡", "1 挡", "最低档", " weakest"],
            "二档": ["二挡", "2 挡", "中等", "中间"],
            "三档": ["三挡", "3 挡", "最高档", "最强"],
        }
    
    def perturb_query(self, query: str, intensity: float = 0.5) -> str:
        """
        Apply semantic perturbation to a query.
        intensity: 0.0-1.0, higher means more aggressive changes
        """
        if not query or len(query.strip()) < 2:
            return query
        
        result = query
        
        # 1. Synonym replacement (40% chance)
        if random.random() < 0.4 * intensity:
            result = self._replace_synonyms(result)
        
        # 2. Slot value variation (30% chance)
        if random.random() < 0.3 * intensity:
            result = self._vary_slots(result)
        
        # 3. Word order variation (20% chance, only for longer queries)
        if random.random() < 0.2 * intensity and len(result) > 6:
            result = self._reorder_words(result)
        
        # 4. Add/remove modifiers (25% chance)
        if random.random() < 0.25 * intensity:
            result = self._modify_intensity(result)
        
        return result
    
    def _replace_synonyms(self, text: str) -> str:
        """Replace words with synonyms"""
        result = text
        for word, syns in self.synonyms.items():
            if word in result and random.random() < 0.4:
                syn = random.choice(syns) if isinstance(syns, list) else syns
                if isinstance(syn, list):
                    syn = random.choice(syn)
                result = result.replace(word, syn, 1)
        return result
    
    def _vary_slots(self, text: str) -> str:
        """Vary slot values"""
        result = text
        for slot, variations in self.slot_variations.items():
            if slot in result and random.random() < 0.5:
                var = random.choice(variations)
                result = result.replace(slot, var, 1)
        return result
    
    def _reorder_words(self, text: str) -> str:
        """Simple word order variation"""
        # Try to move modifier phrases
        patterns = [
            (r'(把 [^的]+) ([A-Z 一二三四五六七八九十]+)', r'\2 \1'),
            (r'([A-Z 一二三四五六七八九十]+) (一下)', r'\2 \1'),
        ]
        
        result = text
        for pattern, replacement in patterns:
            if re.search(pattern, result) and random.random() < 0.3:
                result = re.sub(pattern, replacement, result)
                break
        
        return result
    
    def _modify_intensity(self, text: str) -> str:
        """Add or remove intensity modifiers"""
        intensifiers = ["稍微", "有点", "特别", "非常", "尽量"]
        deintensifiers = ["一下", "一点点", "些"]
        
        result = text
        
        # Add intensifier
        if random.random() < 0.5 and not any(i in result for i in intensifiers):
            pos = random.randint(0, min(3, len(result) - 1))
            intensifier = random.choice(intensifiers)
            result = result[:pos] + intensifier + result[pos:]
        
        # Remove or add softening
        elif random.random() < 0.5:
            if any(d in result for d in deintensifiers):
                # Remove one
                for d in deintensifiers:
                    if d in result:
                        result = result.replace(d, "", 1)
                        break
            else:
                # Add one at the end
                result = result + random.choice(deintensifiers)
        
        return result
    
    def perturb_single_turn(self, turn_data: TurnData, 
                           intensity: float = 0.5) -> TurnData:
        """Perturb a single-turn sample"""
        new_query = self.perturb_query(turn_data.query, intensity)
        return TurnData(
            query=new_query,
            label=turn_data.label,
            carType=turn_data.carType
        )
    
    def perturb_conversation(self, conv: ConversationData,
                            intensity: float = 0.5) -> ConversationData:
        """Perturb all queries in a conversation"""
        new_history = []
        for query, label in conv.history:
            new_query = self.perturb_query(query, intensity)
            new_history.append([new_query, label])
        
        return ConversationData(
            qaId=conv.qaId,
            history=new_history,
            carType=conv.carType
        )
    
    def perturb_batch(self, data_list: List, intensity: float = 0.5,
                     ratio: float = 1.0) -> List:
        """
        Perturb a batch of data.
        Returns original + perturbed samples
        """
        results = list(data_list)
        perturb_count = int(len(data_list) * ratio)
        
        for i in range(perturb_count):
            sample = random.choice(data_list)
            if isinstance(sample, TurnData):
                perturbed = self.perturb_single_turn(sample, intensity)
            elif isinstance(sample, ConversationData):
                perturbed = self.perturb_conversation(sample, intensity)
            else:
                continue
            results.append(perturbed)
        
        return results
