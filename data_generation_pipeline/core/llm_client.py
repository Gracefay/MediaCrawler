# LLM Client for Qwen API
import requests
import json
from typing import List, Dict, Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

class QwenLLMClient:
    def __init__(self, config: Dict[str, Any]):
        self.api_url = config.get('api_url', 'http://localhost:8000/v1/chat/completions')
        self.auth_token = config.get('auth_token', '')
        self.host_header = config.get('host_header', '')
        self.model_name = config.get('model_name', 'qwen2.5-72b')
        self.max_workers = config.get('max_workers', 48)
        
        self.headers = {
            "Content-Type": "application/json"
        }
        if self.auth_token:
            self.headers["Authorization"] = f"Bearer {self.auth_token}"
        if self.host_header:
            self.headers["Host"] = self.host_header
    
    def generate_single(self, prompt: str, system_prompt: Optional[str] = None, 
                       temperature: float = 0.8, max_tokens: int = 512) -> Optional[str]:
        """Generate a single response from the LLM"""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
            return result['choices'][0]['message']['content']
        except Exception as e:
            print(f"LLM API error: {e}")
            return None
    
    def generate_batch(self, prompts: List[Dict], callback=None) -> List[Optional[str]]:
        """
        Generate responses in parallel using thread pool.
        prompts: List of dicts with 'prompt', 'system_prompt' (optional), etc.
        callback: Optional callback function(result, index)
        """
        results = [None] * len(prompts)
        
        def task_wrapper(args):
            idx, prompt_dict = args
            result = self.generate_single(
                prompt=prompt_dict.get('prompt', ''),
                system_prompt=prompt_dict.get('system_prompt'),
                temperature=prompt_dict.get('temperature', 0.8),
                max_tokens=prompt_dict.get('max_tokens', 512)
            )
            if callback:
                callback(result, idx)
            return idx, result
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            tasks = [(i, p) for i, p in enumerate(prompts)]
            futures = [executor.submit(task_wrapper, task) for task in tasks]
            
            for future in as_completed(futures):
                try:
                    idx, result = future.result()
                    results[idx] = result
                except Exception as e:
                    print(f"Task failed: {e}")
        
        return results
    
    def generate_with_retry(self, prompt: str, max_retries: int = 3, 
                           delay: float = 1.0, **kwargs) -> Optional[str]:
        """Generate with retry logic"""
        for attempt in range(max_retries):
            result = self.generate_single(prompt, **kwargs)
            if result is not None:
                return result
            time.sleep(delay * (attempt + 1))
        return None
