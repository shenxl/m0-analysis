"""
LLM客户端模块

支持Deepseek API调用
"""

import time
import json
import requests
from typing import Dict, Optional, Any, List
from ..config import get_settings


class LLMClient:
    """LLM API客户端"""
    
    def __init__(self, settings=None):
        """初始化客户端"""
        self.settings = settings or get_settings()
        self.llm_config = self.settings.llm
        
        if not self.llm_config.api_key:
            raise ValueError("API密钥未设置。请设置DEEPSEEK_API_KEY环境变量")
        
        self.headers = {
            "Authorization": f"Bearer {self.llm_config.api_key}",
            "Content-Type": "application/json"
        }
        
        print(f"[LLMClient] 初始化完成: model={self.llm_config.model}")
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        调用聊天API
        
        Args:
            messages: 消息列表 [{"role": "system/user", "content": "..."}]
            temperature: 温度参数
            max_tokens: 最大生成token数
        
        Returns:
            API响应
        """
        url = f"{self.llm_config.base_url}/v1/chat/completions"
        
        payload = {
            "model": self.llm_config.model,
            "messages": messages,
            "temperature": temperature or self.llm_config.temperature
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        # 重试逻辑
        for attempt in range(self.llm_config.max_retries):
            try:
                response = requests.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    timeout=self.llm_config.timeout
                )
                
                response.raise_for_status()
                return response.json()
                
            except requests.exceptions.RequestException as e:
                if attempt < self.llm_config.max_retries - 1:
                    time.sleep(self.llm_config.retry_delay)
                else:
                    raise RuntimeError(f"API调用失败: {e}")
    
    def analyze(
        self,
        system_prompt: str,
        user_prompt: str,
        parse_json: bool = True
    ) -> Dict[str, Any]:
        """
        分析接口（封装chat调用）
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            parse_json: 是否解析JSON响应
        
        Returns:
            分析结果
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        try:
            response = self.chat(messages)
            
            content = response['choices'][0]['message']['content']
            usage = response.get('usage', {})
            
            result = {
                'success': True,
                'raw_content': content,
                'usage': usage
            }
            
            # 解析JSON
            if parse_json:
                parsed = self._parse_json_response(content)
                result['parsed_result'] = parsed
                result['success'] = parsed is not None
                if parsed is None:
                    result['error'] = 'JSON解析失败'
            
            return result
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'raw_content': None,
                'parsed_result': None
            }
    
    def _parse_json_response(self, content: str) -> Optional[Dict]:
        """
        解析JSON响应
        
        Args:
            content: LLM响应内容
        
        Returns:
            解析后的JSON或None
        """
        # 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass
        
        # 尝试从代码块中提取
        import re
        json_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
        matches = re.findall(json_pattern, content)
        
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue
        
        # 尝试查找JSON对象
        brace_pattern = r'\{[\s\S]*\}'
        matches = re.findall(brace_pattern, content)
        
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue
        
        return None

