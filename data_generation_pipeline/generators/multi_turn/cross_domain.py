# Cross Domain Multi-turn Generator (Type C)
from typing import List, Tuple, Optional
from ...core.schema import IntentLabel, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class CrossDomainGenerator:
    """
    Generate multi-turn conversations with interrupted label sequences.
    Example: Music -> CarControl -> Navigation -> Music
    T-3: 导航到机场 | <label>Navigation</label>
    T-2: 放首歌 | <label>Music</label>
    T-1: 避开拥堵 | <label>Navigation</label>
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_conversation(self, intents_sequence: List[IntentLabel],
                             return_to_intent: Optional[IntentLabel] = None) -> Optional[ConversationData]:
        """
        Generate a cross-domain conversation.
        intents_sequence: The sequence of intents for intermediate turns
        return_to_intent: If specified, the last turn returns to this intent (creating interruption pattern)
        """
        
        if return_to_intent:
            full_sequence = intents_sequence + [return_to_intent]
        else:
            full_sequence = intents_sequence
        
        queries = []
        for i, intent in enumerate(full_sequence):
            query = self._generate_query_for_intent(intent, context_idx=i)
            if query:
                queries.append((query, intent))
        
        if len(queries) < 2:
            return None
        
        return self._build_conversation(queries)
    
    def _generate_query_for_intent(self, intent: IntentLabel, context_idx: int = 0) -> Optional[str]:
        """Generate a query for specific intent, considering context position"""
        
        if self.llm_client:
            intent_def = self.registry.get_intent(intent)
            prompt = f"""请为车载语音助手生成 1 条{intent.value}意图的用户query。
这是多轮对话中的第{context_idx + 1}轮，前面可能聊过其他话题。

要求：
1. query要自然，可以是新话题的开始，也可以承接上文
2. 符合{intent.value}类别特征
3. 只输出query文本，不要其他内容

生成的query：
"""
            response = self.llm_client.generate_single(
                prompt=prompt,
                temperature=0.8,
                max_tokens=128
            )
            if response:
                return response.strip()
        
        # Fallback: use template
        query = self.registry.generate_slot_filled_template(intent)
        if query:
            return query
        
        # Hardcoded fallbacks
        fallbacks = {
            IntentLabel.CarControl: ["打开空调", "座椅通风调到二档", "关闭车窗"],
            IntentLabel.Navigation: ["导航到北京西站", "搜索附近加油站", "避开拥堵路段"],
            IntentLabel.Music: ["播放周杰伦的歌", "随机播放", "收藏这首歌"],
            IntentLabel.CarQA: ["比亚迪汉续航多少", "这车有自动驾驶吗", "保养周期是多久"],
            IntentLabel.ChatQA: ["今天天气怎么样", "讲个笑话", "你叫什么名字"],
            IntentLabel.Refuse: ["asdfgh", "", "   "],
            IntentLabel.Other: ["查一下股票", "预订餐厅", "查看快递"],
        }
        return random.choice(fallbacks.get(intent, ["你好"]))
    
    def _build_conversation(self, queries_with_labels: List[Tuple[str, IntentLabel]]) -> ConversationData:
        """Build ConversationData from queries and labels"""
        history = []
        for query, intent in queries_with_labels:
            label_str = f"<label>{intent.value}</label>"
            history.append([query, label_str])
        
        return ConversationData(
            qaId="",
            history=history,
            carType=None
        )
    
    def generate_batch(self, count: int, min_turns: int = 3, max_turns: int = 6) -> List[ConversationData]:
        """Generate multiple cross-domain conversations"""
        results = []
        all_intents = list(IntentLabel)
        
        for _ in range(count):
            # Random sequence length
            seq_length = random.randint(min_turns - 1, max_turns - 1)
            
            # Select random intents ensuring diversity
            sequence = random.sample(all_intents, min(seq_length, len(all_intents)))
            
            # 30% chance to have return-to pattern (e.g., A->B->C->A)
            if random.random() < 0.3 and len(sequence) >= 2:
                return_intent = sequence[0]
                conv = self.generate_conversation(sequence[1:], return_to_intent=return_intent)
            else:
                conv = self.generate_conversation(sequence)
            
            if conv:
                results.append(conv)
        
        return results
