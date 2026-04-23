# Bilingual Switch Generator (Type E)
from typing import List, Tuple, Optional
from ...core.schema import IntentLabel, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class BilingualGenerator:
    """
    Generate multi-turn conversations with Chinese-English language switching.
    Trains model to handle rapid language switches.
    
    Example:
    T-2: 播放音乐 | <label>Music</label>
    T-1: Play the next song | <label>Music</label>
    T: 音量调大 | <label>CarControl</label>
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_conversation(self, intents: List[IntentLabel], 
                             start_language: str = "zh") -> Optional[ConversationData]:
        """
        Generate bilingual conversation.
        start_language: 'zh' for Chinese first, 'en' for English first
        """
        
        queries = []
        current_lang = start_language
        
        for intent in intents:
            query = self._generate_query(intent, language=current_lang)
            if query:
                queries.append((query, intent))
            
            # Switch language for next turn (50% chance) or alternate
            if random.random() < 0.5:
                current_lang = "en" if current_lang == "zh" else "zh"
        
        if len(queries) < 2:
            return None
        
        return self._build_conversation(queries)
    
    def _generate_query(self, intent: IntentLabel, language: str = "zh") -> Optional[str]:
        """Generate query in specified language"""
        
        if self.llm_client:
            lang_name = "中文" if language == "zh" else "English"
            intent_def = self.registry.get_intent(intent)
            
            prompt = f"""请为车载语音助手生成 1 条{lang_name}的{intent.value}意图用户query。

要求：
1. 使用自然的{lang_name}表达
2. 符合车载场景
3. 只输出query文本

生成的query：
"""
            response = self.llm_client.generate_single(
                prompt=prompt,
                temperature=0.8,
                max_tokens=128
            )
            if response:
                return response.strip()
        
        # Fallback bilingual templates
        bilingual_templates = {
            IntentLabel.CarControl: {
                "zh": ["打开空调", "座椅通风开启", "车窗降下", "温度调低", "打开加热"],
                "en": ["Turn on AC", "Open the window", "Seat ventilation on", "Lower the temperature", "Start heating"]
            },
            IntentLabel.Navigation: {
                "zh": ["导航到机场", "搜索加油站", "避开拥堵", "回家", "去公司"],
                "en": ["Navigate to airport", "Find gas station", "Avoid traffic", "Go home", "Drive to office"]
            },
            IntentLabel.Music: {
                "zh": ["播放音乐", "下一首", "暂停", "收藏这首歌", "随机播放"],
                "en": ["Play music", "Next song", "Pause", "Like this song", "Shuffle play"]
            },
            IntentLabel.CarQA: {
                "zh": ["续航多少公里", "有自动驾驶吗", "保养周期", "油耗多少", "保修几年"],
                "en": ["What's the range", "Does it have autopilot", "Maintenance schedule", "Fuel consumption", "Warranty period"]
            },
            IntentLabel.ChatQA: {
                "zh": ["你叫什么", "讲个笑话", "今天天气", "几点了", "你是谁"],
                "en": ["What's your name", "Tell a joke", "Weather today", "What time is it", "Who are you"]
            },
            IntentLabel.Refuse: {
                "zh": ["...", "嗯", "", "asdf"],
                "en": ["...", "um", "", "random"]
            },
            IntentLabel.Other: {
                "zh": ["查股票", "订餐厅", "看快递", "设闹钟", "查汇率"],
                "en": ["Check stocks", "Book restaurant", "Track package", "Set alarm", "Currency rate"]
            }
        }
        
        templates = bilingual_templates.get(intent, {"zh": ["你好"], "en": ["Hello"]})
        return random.choice(templates.get(language, templates["zh"]))
    
    def _build_conversation(self, queries_with_labels: List[Tuple[str, IntentLabel]]) -> ConversationData:
        """Build ConversationData"""
        history = []
        for query, intent in queries_with_labels:
            label_str = f"<label>{intent.value}</label>"
            history.append([query, label_str])
        
        return ConversationData(qaId="", history=history, carType=None)
    
    def generate_batch(self, count: int, min_turns: int = 2, max_turns: int = 4) -> List[ConversationData]:
        """Generate multiple bilingual conversations"""
        results = []
        all_intents = list(IntentLabel)
        
        for _ in range(count):
            seq_length = random.randint(min_turns, max_turns)
            intents = [random.choice(all_intents) for _ in range(seq_length)]
            start_lang = random.choice(["zh", "en"])
            
            conv = self.generate_conversation(intents, start_lang)
            if conv:
                results.append(conv)
        
        return results
