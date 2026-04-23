# Omission/Pronoun Multi-turn Generator (Type D)
from typing import List, Tuple, Optional
from ...core.schema import IntentLabel, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class OmissionPronounGenerator:
    """
    Generate multi-turn conversations with pattern shift.
    Type D: History has 4-5 consecutive same labels, then suddenly changes.
    Trains model not to be trapped by patterns.
    
    Example:
    T-4: 打开空调 | <label>CarControl</label>
    T-3: 调低温度 | <label>CarControl</label>
    T-2: 风量调小 | <label>CarControl</label>
    T-1: 导航回家 | <label>Navigation</label>  <- sudden shift!
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_conversation(self, base_intent: IntentLabel, shift_intent: IntentLabel,
                             consecutive_count: int = 4) -> Optional[ConversationData]:
        """
        Generate conversation with pattern shift.
        base_intent: The intent for consecutive turns
        shift_intent: The intent for the final turn (pattern break)
        consecutive_count: Number of consecutive same-intent turns before shift
        """
        
        queries = []
        
        # Generate consecutive same-intent turns
        for i in range(consecutive_count):
            query = self._generate_query_with_omission(base_intent, turn_idx=i)
            if query:
                queries.append((query, base_intent))
        
        # Add the shift turn
        shift_query = self._generate_query_for_intent(shift_intent, is_shift=True)
        if shift_query:
            queries.append((shift_query, shift_intent))
        
        if len(queries) < 2:
            return None
        
        return self._build_conversation(queries)
    
    def _generate_query_with_omission(self, intent: IntentLabel, turn_idx: int) -> Optional[str]:
        """Generate query with increasing omission as turns progress"""
        
        if self.llm_client and turn_idx > 0:
            intent_def = self.registry.get_intent(intent)
            prompt = f"""请为车载语音助手生成 1 条{intent.value}意图的用户query。
这是连续第{turn_idx + 1}轮相同意图的对话，用户会使用省略或代词表达。

要求：
1. 使用省略句或代词（如"再低点"、"这个关掉"、"下一个"）
2. 不要完整的主谓宾结构
3. 只输出query文本

生成的query：
"""
            response = self.llm_client.generate_single(
                prompt=prompt,
                temperature=0.8,
                max_tokens=64
            )
            if response:
                return response.strip()
        
        # Rule-based omission templates
        omission_templates = {
            IntentLabel.CarControl: [
                ["打开空调", "调低温度", "风量减小", "再冷一点", "关闭"],
                ["座椅通风打开", "调高一档", "再强点", "关掉", "按摩打开"],
                ["车窗降下", "全部关闭", "留条缝", "驾驶位开窗", "都关上"]
            ],
            IntentLabel.Music: [
                ["播放音乐", "下一首", "暂停", "音量加大", "收藏"],
                ["随机播放", "这首不错", "上一首", "歌手是谁", "循环播放"]
            ],
            IntentLabel.Navigation: [
                ["导航到机场", "避开拥堵", "还有多远", "重新规划", "添加途经点"],
                ["搜索加油站", "放大地图", "切换路线", "到达时间", "附近餐厅"]
            ],
        }
        
        templates = omission_templates.get(intent, [["你好", "继续", "好的", "再说", "结束"]])
        selected = random.choice(templates)
        
        if turn_idx < len(selected):
            return selected[turn_idx]
        return random.choice(selected)
    
    def _generate_query_for_intent(self, intent: IntentLabel, is_shift: bool = False) -> Optional[str]:
        """Generate query for shift intent"""
        query = self.registry.generate_slot_filled_template(intent)
        if query:
            return query
        
        fallbacks = {
            IntentLabel.CarControl: ["打开空调", "座椅加热开启", "车窗关闭"],
            IntentLabel.Navigation: ["导航到北京", "搜索停车场", "回家"],
            IntentLabel.Music: ["放首歌", "播放新闻", "来点轻音乐"],
            IntentLabel.CarQA: ["这车油耗多少", "有自动驾驶吗", "保修几年"],
            IntentLabel.ChatQA: ["你几岁了", "讲个故事", "今天日期"],
            IntentLabel.Refuse: ["...", "嗯", ""],
            IntentLabel.Other: ["查天气", "定闹钟", "查汇率"],
        }
        return random.choice(fallbacks.get(intent, ["你好"]))
    
    def _build_conversation(self, queries_with_labels: List[Tuple[str, IntentLabel]]) -> ConversationData:
        """Build ConversationData"""
        history = []
        for query, intent in queries_with_labels:
            label_str = f"<label>{intent.value}</label>"
            history.append([query, label_str])
        
        return ConversationData(qaId="", history=history, carType=None)
    
    def generate_batch(self, count: int) -> List[ConversationData]:
        """Generate multiple pattern-shift conversations"""
        results = []
        all_intents = list(IntentLabel)
        
        for _ in range(count):
            # Select base and shift intents (must be different)
            base_intent = random.choice(all_intents)
            shift_options = [i for i in all_intents if i != base_intent]
            shift_intent = random.choice(shift_options)
            
            consecutive = random.randint(3, 5)
            conv = self.generate_conversation(base_intent, shift_intent, consecutive)
            if conv:
                results.append(conv)
        
        return results
