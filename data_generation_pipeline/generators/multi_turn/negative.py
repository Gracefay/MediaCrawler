# Negative/Refuse Sample Generator
from typing import List, Optional
from ...core.schema import IntentLabel, ConversationData
from ...core.intent_registry import IntentRegistry
from ...core.llm_client import QwenLLMClient
import random

class NegativeGenerator:
    """
    Generate negative/refuse samples (Refuse label).
    These are non-interactions or semantically incomplete inputs.
    
    Categories:
    - Empty/noise input
    - Non-human interaction (ASR errors, system noise)
    - Severely incomplete semantics
    - Accidental triggers
    """
    
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_negative_sample(self, category: str = "mixed") -> Optional[ConversationData]:
        """Generate a negative/refuse sample"""
        
        if self.llm_client:
            prompt = f"""请生成 1 条车载语音助手的负样本query，类别：{category}。

类别说明：
- noise: ASR 识别错误、背景噪音、无意义音节
- incomplete: 语义严重缺失、只说了一半
- accidental: 误触发、非人声交互
- empty: 空白、纯标点、语气词

要求：
1. 这些样本不应该被分类到任何具体意图
2. 符合真实车载场景的负样本特征
3. 只输出query文本

生成的query：
"""
            response = self.llm_client.generate_single(
                prompt=prompt,
                temperature=0.9,
                max_tokens=64
            )
            if response:
                query = response.strip()
                return self._build_sample(query)
        
        # Rule-based negative templates
        templates = self._get_negative_templates()
        
        if category == "mixed":
            all_templates = []
            for cat_templates in templates.values():
                all_templates.extend(cat_templates)
            query = random.choice(all_templates) if all_templates else "..."
        elif category in templates:
            query = random.choice(templates[category])
        else:
            query = random.choice(templates["noise"])
        
        return self._build_sample(query)
    
    def _get_negative_templates(self) -> dict:
        """Get predefined negative sample templates"""
        return {
            "noise": [
                "asdfgh",
                "呃呃呃",
                "喂喂",
                "测试测试",
                "嘟嘟嘟",
                "。。。。",
                "？？？",
                "嗯嗯啊啊",
                "woshi shui",
                "12345"
            ],
            "incomplete": [
                "那个...",
                "我想",
                "帮我",
                "能不能",
                "如果",
                "算了",
                "等一下",
                "让我想想"
            ],
            "accidental": [
                "",
                "   ",
                "。",
                "，",
                "？",
                "（咳嗽声）",
                "（笑声）",
                "[音乐]",
                "[噪音]"
            ],
            "empty": [
                "...",
                "嗯",
                "哦",
                "啊",
                "呃",
                "嘛",
                "呢"
            ]
        }
    
    def _build_sample(self, query: str) -> ConversationData:
        """Build single-turn negative sample"""
        label_str = "<label>Refuse</label>"
        history = [[query, label_str]]
        
        return ConversationData(qaId="", history=history, carType=None)
    
    def generate_batch(self, count: int, categories: List[str] = None) -> List[ConversationData]:
        """Generate multiple negative samples"""
        if categories is None:
            categories = ["noise", "incomplete", "accidental", "empty"]
        
        results = []
        per_cat = count // len(categories)
        
        for cat in categories:
            for _ in range(per_cat):
                conv = self.generate_negative_sample(cat)
                if conv:
                    results.append(conv)
        
        # Fill remaining
        remaining = count - len(results)
        for _ in range(remaining):
            conv = self.generate_negative_sample("mixed")
            if conv:
                results.append(conv)
        
        return results
