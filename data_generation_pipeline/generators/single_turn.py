# Single-turn Seed Generator
from typing import List, Optional
from ..core.schema import IntentLabel, TurnData, IntentDefinition
from ..core.intent_registry import IntentRegistry
from ..core.llm_client import QwenLLMClient
import random

class SingleTurnGenerator:
    def __init__(self, registry: IntentRegistry, llm_client: Optional[QwenLLMClient] = None):
        self.registry = registry
        self.llm_client = llm_client
    
    def generate_from_templates(self, intent: IntentLabel, count: int) -> List[TurnData]:
        """Generate seed data by filling slots in templates"""
        intent_def = self.registry.get_intent(intent)
        if not intent_def:
            return []
        
        results = []
        for _ in range(count):
            query = self.registry.generate_slot_filled_template(intent)
            if query:
                turn = TurnData(
                    query=query,
                    label=intent,
                    carType=None
                )
                results.append(turn)
        
        return results
    
    def generate_with_llm(self, intent: IntentLabel, count: int, 
                         system_prompt: Optional[str] = None) -> List[TurnData]:
        """Use LLM to generate diverse seed queries based on intent definition"""
        if not self.llm_client:
            return self.generate_from_templates(intent, count)
        
        intent_def = self.registry.get_intent(intent)
        if not intent_def:
            return []
        
        # Build prompt for LLM
        prompt = f"""请为车载语音助手生成{count}条用户query，意图类别为：{intent.value}
意图定义：{intent_def.description}
可用槽位：{intent_def.slots}
参考模板：{intent_def.templates[:5]}

要求：
1. 每条query必须自然、口语化
2. 覆盖不同的槽位组合
3. 输出格式：每行一条query，不要编号
4. 确保语义清晰，符合{intent.value}类别特征

生成的query列表：
"""
        
        response = self.llm_client.generate_single(
            prompt=prompt,
            system_prompt=system_prompt or "你是一个专业的车载语音助手数据生成专家。",
            temperature=0.9,
            max_tokens=1024
        )
        
        if not response:
            return self.generate_from_templates(intent, count)
        
        # Parse response
        queries = [q.strip() for q in response.split('\n') if q.strip()]
        results = []
        for query in queries[:count]:
            turn = TurnData(query=query, label=intent, carType=None)
            results.append(turn)
        
        return results
    
    def generate_all_seeds(self, counts_per_intent: dict, use_llm: bool = False) -> List[TurnData]:
        """Generate seeds for all intents"""
        all_seeds = []
        
        for intent_str, count in counts_per_intent.items():
            intent = IntentLabel(intent_str)
            if use_llm and self.llm_client:
                seeds = self.generate_with_llm(intent, count)
            else:
                seeds = self.generate_from_templates(intent, count)
            all_seeds.extend(seeds)
        
        return all_seeds
