# Same Domain Multi-turn Generator (Type B)
from typing import List, Tuple, Optional
from ...core.schema import IntentLabel, TurnData, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class SameDomainGenerator:
    """
    Generate multi-turn conversations where all turns belong to the same intent domain.
    Example: Music -> Music -> Music with pronoun references
    T-2: 搜青花瓷 | <label>Music</label>
    T-1: 第 6 首 | <label>Music</label>
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_conversation(self, intent: IntentLabel, turn_count: int = 3,
                             base_query: Optional[str] = None) -> Optional[ConversationData]:
        """Generate a same-domain multi-turn conversation"""
        
        if not self.llm_client:
            return self._generate_rule_based(intent, turn_count, base_query)
        
        # Use LLM to generate coherent multi-turn dialogue
        intent_def = self.registry.get_intent(intent)
        prompt = f"""请生成一个{turn_count}轮的车载语音对话，所有轮次都属于{intent.value}意图。

意图定义：{intent_def.description if intent_def else ''}
参考示例：{intent_def.examples[:3] if intent_def and intent_def.examples else '无'}

要求：
1. 第 1 轮是完整的请求，后续轮次使用代词或省略表达（如"这个"、"调到最大"、"下一首"）
2. 每轮都必须保持{intent.value}意图
3. 输出格式严格为：
   Q1: [query]
   Q2: [query]
   ...
   Qn: [query]

起始话题：{base_query if base_query else '随机'}
"""
        
        response = self.llm_client.generate_single(
            prompt=prompt,
            system_prompt=f"你是车载语音对话生成专家，擅长生成{intent.value}领域的多轮对话。",
            temperature=0.8,
            max_tokens=512
        )
        
        if not response:
            return self._generate_rule_based(intent, turn_count, base_query)
        
        # Parse response
        queries = []
        for line in response.split('\n'):
            if line.strip().startswith('Q'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    queries.append(parts[1].strip())
        
        if len(queries) < 2:
            return self._generate_rule_based(intent, turn_count, base_query)
        
        return self._build_conversation(queries, intent)
    
    def _generate_rule_based(self, intent: IntentLabel, turn_count: int,
                            base_query: Optional[str]) -> Optional[ConversationData]:
        """Rule-based fallback generation"""
        intent_def = self.registry.get_intent(intent)
        if not intent_def or not intent_def.templates:
            return None
        
        # Generate first turn
        if base_query:
            queries = [base_query]
        else:
            first_query = self.registry.generate_slot_filled_template(intent)
            if not first_query:
                return None
            queries = [first_query]
        
        # Generate follow-up turns with pronouns/omissions
        pronoun_templates = {
            IntentLabel.Music: ["下一首", "暂停", "音量调大", "这首是谁唱的", "收藏", "上一首"],
            IntentLabel.Navigation: ["避开拥堵", "重新规划", "还有多远", "放大地图", "搜索附近加油站", "添加途经点"],
            IntentLabel.CarControl: ["调到最大", "关闭", "再高一点", "打开按摩", "设置记忆座椅", "通风调强"],
            IntentLabel.ChatQA: ["为什么", "详细说说", "还有吗", "举个例子", "真的吗", "然后呢"],
        }
        
        followups = pronoun_templates.get(intent, ["继续", "再说一遍", "具体点", "好的"])
        
        for _ in range(turn_count - 1):
            queries.append(random.choice(followups))
        
        return self._build_conversation(queries, intent)
    
    def _build_conversation(self, queries: List[str], intent: IntentLabel) -> ConversationData:
        """Build ConversationData from queries"""
        history = []
        for query in queries:
            label_str = f"<label>{intent.value}</label>"
            history.append([query, label_str])
        
        return ConversationData(
            qaId="",
            history=history,
            carType=None
        )
    
    def generate_batch(self, intent: IntentLabel, count: int, 
                      turn_counts: List[int] = [3, 4, 5]) -> List[ConversationData]:
        """Generate multiple same-domain conversations"""
        results = []
        for i in range(count):
            turn_count = random.choice(turn_counts)
            conv = self.generate_conversation(intent, turn_count)
            if conv:
                results.append(conv)
        return results
