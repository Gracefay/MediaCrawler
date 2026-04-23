# Label-Semantic Conflict Generator
from typing import List, Tuple, Optional
from ...core.schema import IntentLabel, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class ConflictGenerator:
    """
    Generate data with label-semantics conflict.
    The query semantics suggest one intent, but the label is different.
    Trains model to handle ambiguous or tricky cases.
    
    Example:
    Query: "我想听导航语音" (sounds like Music) -> Label: <label>Navigation</label>
    Query: "空调太冷了" (sounds like CarControl complaint) -> Label: <label>ChatQA</label>
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_conflict_sample(self, surface_intent: IntentLabel, 
                                 actual_label: IntentLabel) -> Optional[ConversationData]:
        """
        Generate a sample where surface meaning suggests surface_intent
        but the actual label is actual_label.
        """
        
        if self.llm_client:
            prompt = f"""请生成 1 条车载语音助手用户query，要求：

表面语义看起来像{surface_intent.value}意图，但实际应该标注为{actual_label.value}。

示例场景：
- 表面像 Music 但实际是 Navigation: "我想听导航的语音提示"
- 表面像 CarControl 但实际是 ChatQA: "空调为什么这么冷"（抱怨而非控制）
- 表面像 Navigation 但实际是 CarQA: "这车导航用什么地图"

只输出query文本，不要其他内容。

生成的query：
"""
            response = self.llm_client.generate_single(
                prompt=prompt,
                temperature=0.9,
                max_tokens=128
            )
            if response:
                query = response.strip()
                return self._build_single_turn(query, actual_label)
        
        # Rule-based conflict templates
        conflict_templates = self._get_conflict_templates()
        key = (surface_intent, actual_label)
        
        if key in conflict_templates:
            query = random.choice(conflict_templates[key])
            return self._build_single_turn(query, actual_label)
        
        return None
    
    def _get_conflict_templates(self) -> dict:
        """Get predefined conflict templates"""
        return {
            (IntentLabel.Music, IntentLabel.Navigation): [
                "我想听导航说话的声音",
                "播放导航语音包",
                "有没有郭德纲的导航语音"
            ],
            (IntentLabel.CarControl, IntentLabel.ChatQA): [
                "空调为什么总是自动开启",
                "车窗能不能自动关",
                "座椅加热费电吗"
            ],
            (IntentLabel.Navigation, IntentLabel.CarQA): [
                "这车导航是什么系统的",
                "导航流量要钱吗",
                "原厂导航好用吗"
            ],
            (IntentLabel.Music, IntentLabel.CarControl): [
                "音乐声音太小了调大点",  # Could be control
                "关掉音乐"  # Actually control
            ],
            (IntentLabel.ChatQA, IntentLabel.Refuse): [
                "嗯...那个...",
                "算了没事",
                "我就试试"
            ],
            (IntentLabel.CarControl, IntentLabel.Other): [
                "空调滤芯哪里买",
                "座椅皮套怎么清洗",
                "胎压监测准吗"
            ]
        }
    
    def _build_single_turn(self, query: str, label: IntentLabel) -> ConversationData:
        """Build single-turn conversation"""
        label_str = f"<label>{label.value}</label>"
        history = [[query, label_str]]
        
        return ConversationData(qaId="", history=history, carType=None)
    
    def generate_batch(self, count: int) -> List[ConversationData]:
        """Generate multiple conflict samples"""
        results = []
        all_intents = list(IntentLabel)
        
        for _ in range(count):
            # Select conflicting pair
            surface = random.choice(all_intents)
            actual = random.choice([i for i in all_intents if i != surface])
            
            conv = self.generate_conflict_sample(surface, actual)
            if conv:
                results.append(conv)
        
        return results
