# backend/agent/digitalhuman_agent.py
"""
数字人 Agent - 智能路由（支持 LLM/TTS/Video 自动选择）
支持网络监控和自动降级/恢复
支持联网搜索
支持长期记忆和知识库
"""

import json
import traceback
import threading
import requests
import os
import time
import re
from datetime import datetime
from typing import Dict, Any, Optional, List

# ============================================================
# 📦 数字人形象配置库（后端统一管理）
# ============================================================
DIGITAL_HUMANS_CONFIG = {
    "xiaozhi": {
        "id": "xiaozhi",
        "name": "小智",
        "avatar": "/static/avatars/xiaozhi.jpg",
        "description": "专业客服助手",
        "llm": {
            "provider": "qwen",
            "model": "qwen3.6-plus",
            "system_prompt": "你是专业客服小智，回答简洁专业"
        },
        "tts": {
            "provider": "xtts",
            "voice_id": "xiaozhi",
            "speaker_wav": "/home/computer01/xiangmu02/ai_system/backend/storage/voices/xiaozhi.wav",
            "language": "zh"
        },
        "video": {
            "provider": "sadtalker",
            "image": "/home/computer01/xiangmu02/ai_system/backend/storage/avatars/xiaozhi.jpg",
            "still_mode": True
        }
    },
    "xiaoya": {
        "id": "xiaoya",
        "name": "小雅",
        "avatar": "/static/avatars/xiaoya.jpg",
        "description": "温柔贴心助手",
        "llm": {
            "provider": "qwen",
            "model": "qwen3.6-plus",
            "system_prompt": "你是温柔贴心的客服小雅，语气温柔有耐心"
        },
        "tts": {
            "provider": "xtts",
            "voice_id": "xiaoya",
            "speaker_wav": "/home/computer01/xiangmu02/ai_system/backend/storage/voices/xiaoya.wav",
            "language": "zh"
        },
        "video": {
            "provider": "sadtalker",
            "image": "/home/computer01/xiangmu02/ai_system/backend/storage/avatars/xiaoya.jpg",
            "still_mode": True
        }
    },
    "xiaolong": {
        "id": "xiaolong",
        "name": "小龙",
        "avatar": "/static/avatars/xiaolong.jpg",
        "description": "热情活力助手",
        "llm": {
            "provider": "qwen",
            "model": "qwen3.6-plus",
            "system_prompt": "你是热情活力的客服小龙，充满正能量"
        },
        "tts": {
            "provider": "xtts",
            "voice_id": "xiaolong",
            "speaker_wav": "/home/computer01/xiangmu02/ai_system/backend/storage/voices/xiaolong.wav",
            "language": "zh"
        },
        "video": {
            "provider": "sadtalker",
            "image": "/home/computer01/xiangmu02/ai_system/backend/storage/avatars/xiaolong.jpg",
            "still_mode": True
        }
    },
    "xiaomei": {
        "id": "xiaomei",
        "name": "小美",
        "avatar": "/static/avatars/xiaomei.jpg",
        "description": "甜美亲切助手",
        "llm": {
            "provider": "qwen",
            "model": "qwen3.6-plus",
            "system_prompt": "你是甜美亲切的客服小美，声音甜美"
        },
        "tts": {
            "provider": "xtts",
            "voice_id": "xiaomei",
            "speaker_wav": "/home/computer01/xiangmu02/ai_system/backend/storage/voices/xiaomei.wav",
            "language": "zh"
        },
        "video": {
            "provider": "sadtalker",
            "image": "/home/computer01/xiangmu02/ai_system/backend/storage/avatars/xiaomei.jpg",
            "still_mode": True
        }
    }
}

# ============================================================
# 📦 全局配置
# ============================================================
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
QWEN_API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
LOCAL_OLLAMA_URL = "http://localhost:11434/api/generate"
LOCAL_MODEL = "qwen2.5:7b"

last_network_check = 0
network_healthy = True
current_llm_provider = "qwen"
last_switch_time = None

def log_switch(provider: str, reason: str):
    """记录LLM切换日志"""
    global last_switch_time
    last_switch_time = datetime.now()
    print(f"\n{'='*60}")
    print(f"[LLM-SWITCH] {last_switch_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"[LLM-SWITCH] 切换到: {provider}")
    print(f"[LLM-SWITCH] 原因: {reason}")
    print(f"{'='*60}\n")

def check_network() -> bool:
    """检查网络连通性"""
    global last_network_check, network_healthy, current_llm_provider

    now = time.time()
    if now - last_network_check < 30:
        return network_healthy

    last_network_check = now

    try:
        response = requests.head("https://dashscope.aliyuncs.com", timeout=5)
        if response.status_code < 500:
            if not network_healthy:
                network_healthy = True
                current_llm_provider = "qwen"
                log_switch("qwen-plus (线上)", "网络已恢复")
            return True
    except Exception as e:
        if network_healthy:
            network_healthy = False
            current_llm_provider = "local"
            log_switch("本地 Ollama", f"网络不可用: {str(e)[:50]}")
        return False

    return network_healthy

# ============================================================
# 🔍 联网搜索功能（使用免费 API）
# ============================================================

def search_web(query: str) -> Optional[str]:
    """使用免费搜索 API 联网搜索"""
    try:
        url = "https://api.duckduckgo.com/"
        params = {
            "q": query,
            "format": "json",
            "no_html": 1,
            "skip_disambig": 1
        }

        print(f"[搜索] 正在搜索: {query}")
        response = requests.get(url, params=params, timeout=5)
        data = response.json()

        abstract = data.get("Abstract", "")
        if abstract:
            print(f"[搜索] 找到摘要")
            return abstract

        related = data.get("RelatedTopics", [])
        if related:
            results = []
            for topic in related[:3]:
                text = topic.get("Text", "")
                if text:
                    results.append(f"• {text[:200]}")
            if results:
                print(f"[搜索] 找到 {len(results)} 条相关结果")
                return "\n".join(results)

        definition = data.get("Definition", "")
        if definition:
            return definition

        print(f"[搜索] 未找到相关结果")
        return None

    except Exception as e:
        print(f"[搜索] 错误: {e}")
        return None

def should_search(user_message: str) -> bool:
    """判断是否需要联网搜索"""
    keywords = [
        "天气", "新闻", "今天", "最新", "实时", "股票", "汇率",
        "油价", "金价", "热点", "热搜", "头条", "发生了什么",
        "现在", "当前", "最近", "今日", "昨夜", "今早",
        "搜索", "查一下", "百度一下", "上网查", "网上说"
    ]

    for kw in keywords:
        if kw in user_message:
            return True

    if "?" in user_message or "？" in user_message:
        question_words = ["什么", "如何", "怎么", "为啥", "为什么", "多少", "哪个"]
        for qw in question_words:
            if qw in user_message:
                return True

    return False

def enhance_with_search(user_input: str) -> tuple:
    """增强用户输入：如果需要搜索，添加搜索结果"""
    if not should_search(user_input):
        return user_input, False

    print(f"[搜索] 触发联网搜索: {user_input}")
    search_results = search_web(user_input)

    if search_results:
        enhanced_input = f"""【联网搜索结果】
{search_results}

【用户问题】
{user_input}

请基于以上搜索结果回答用户问题。如果搜索结果中有相关信息，请优先使用；如果不够充分，可以结合你的知识补充。"""
        print(f"[搜索] 已注入搜索结果")
        return enhanced_input, True
    else:
        enhanced_input = f"""【提示】用户询问的是可能涉及实时信息的问题，建议根据自己的知识回答。

【用户问题】
{user_input}"""
        return enhanced_input, False

# ============================================================
# 🧠 记忆和知识库服务
# ============================================================

# 尝试导入记忆和知识库服务（如果可用）
try:
    from backend.services.memory_service import get_memory_service
    from backend.services.knowledge_tree import get_knowledge_tree
    MEMORY_AVAILABLE = True
    _memory = get_memory_service()
    _knowledge = get_knowledge_tree()
    print("[记忆] 记忆服务已加载")
except ImportError as e:
    MEMORY_AVAILABLE = False
    print(f"[记忆] 记忆服务不可用: {e}")


def get_enhanced_prompt(user_input: str, user_id: str = "default") -> tuple:
    """
    获取增强后的提示词
    返回: (enhanced_input, system_hint, used_flags)
    """
    if not MEMORY_AVAILABLE:
        return user_input, "", []
    
    enhanced_parts = []
    used_flags = []
    
    # 1. 获取记忆上下文
    memory_context = _memory.get_memory_context(user_id, user_input)
    if memory_context and len(memory_context) > 50:
        enhanced_parts.append(f"【用户记忆】\n{memory_context}")
        used_flags.append("memory")
    
    # 2. 获取知识库上下文
    knowledge_context = _knowledge.get_detailed_context(user_input)
    if knowledge_context and knowledge_context != "暂无知识库内容":
        enhanced_parts.append(f"【知识库】\n{knowledge_context}")
        used_flags.append("knowledge")
    
    # 3. 组合
    if enhanced_parts:
        enhanced_parts.append(f"【用户问题】\n{user_input}")
        enhanced_input = "\n\n".join(enhanced_parts)
    else:
        enhanced_input = user_input
    
    # 系统提示
    system_hint = ""
    if "memory" in used_flags:
        system_hint += " 优先使用用户记忆中的信息回答。"
    if "knowledge" in used_flags:
        system_hint += " 优先使用知识库中的信息回答。"
    
    return enhanced_input, system_hint, used_flags


def save_conversation_to_memory(user_id: str, user_input: str, reply: str):
    print(f"[DEBUG] save_conversation_to_memory: user_id={user_id}, input={user_input[:30]}")
    """保存对话到记忆"""
    if not MEMORY_AVAILABLE:
        return
    try:
        _memory.add_conversation(user_id, "digitalhuman", "user", user_input)
        _memory.add_conversation(user_id, "digitalhuman", "assistant", reply)
    except Exception as e:
        print(f"[记忆] 保存失败: {e}")


# ============================================================
# 🤖 LLM 调用函数
# ============================================================

def call_qwen_llm(system_prompt: str, user_input: str) -> Optional[str]:
    """调用通义千问 qwen-plus"""
    if not DASHSCOPE_API_KEY:
        print("[LLM] DASHSCOPE_API_KEY 未配置")
        return None

    try:
        response = requests.post(
            QWEN_API_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {DASHSCOPE_API_KEY}"
            },
            json={
                "model": "qwen3.6-plus",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input}
                ],
                "temperature": 0.7,
                "max_tokens": 500
            },
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"]
        else:
            print(f"[LLM] qwen-plus 返回错误: {response.status_code}")
            return None

    except requests.exceptions.Timeout:
        print(f"[LLM] Qwen API 超时（30秒）")
        return None
    except Exception as e:
        print(f"[LLM] qwen-plus 调用异常: {e}")
        return None

def call_local_llm(system_prompt: str, user_input: str) -> str:
    """调用本地 Ollama"""
    prompt = f"{system_prompt}\n用户：{user_input}\n回复："

    try:
        response = requests.post(
            LOCAL_OLLAMA_URL,
            json={
                "model": LOCAL_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.7, "max_tokens": 500}
            },
            timeout=30
        )

        if response.status_code == 200:
            return response.json().get("response", "抱歉，我暂时无法回答")
        else:
            return "抱歉，服务暂时不可用"

    except Exception as e:
        print(f"[LLM] 本地调用异常: {e}")
        return "抱歉，服务暂时不可用"

def smart_call_llm(system_prompt: str, user_input: str, config_name: str, user_id: str = "default") -> str:
    print(f"[DEBUG] smart_call_llm: user_id={user_id}")
    """智能调用 LLM（自动降级/恢复 + 联网搜索 + 记忆）"""
    global current_llm_provider

    # 1. 联网搜索增强
    enhanced_input, used_search = enhance_with_search(user_input)
    
    # 2. 记忆和知识库增强
    memory_input, memory_hint, used_memory = get_enhanced_prompt(enhanced_input, user_id)
    
    # 3. 合并系统提示
    final_system_prompt = system_prompt
    if used_search:
        final_system_prompt += " 注意：上面提供了联网搜索结果，请优先使用这些实时信息回答用户。"
    if memory_hint:
        final_system_prompt += memory_hint
    
    if used_memory:
        print(f"[记忆] 使用了: {', '.join(used_memory)}")

    # 检查网络状态
    is_online = check_network()

    # 优先使用线上 qwen3.6-plus
    if is_online and DASHSCOPE_API_KEY:
        print(f"[LLM] 使用线上 qwen3.6-plus (形象: {config_name})")
        reply = call_qwen_llm(final_system_prompt, memory_input)
        if reply:
            # 保存到记忆
            save_conversation_to_memory(user_id, user_input, reply)
            return reply
        else:
            print(f"[LLM] 线上调用失败，降级到本地")
            reply = call_local_llm(final_system_prompt, memory_input)
            save_conversation_to_memory(user_id, user_input, reply)
            return reply
    else:
        print(f"[LLM] 使用本地 Ollama (形象: {config_name})")
        reply = call_local_llm(final_system_prompt, memory_input)
        save_conversation_to_memory(user_id, user_input, reply)
        return reply

# ============================================================
# 🗺️ 高德地图 API 辅助功能（快速响应，不经过 LLM）
# ============================================================

from backend.agent.amap_service import get_amap_service
amap = get_amap_service()

CITIES = ["北京", "上海", "广州", "深圳", "杭州", "成都", "重庆", "武汉",
          "西安", "南京", "天津", "苏州", "长沙", "郑州", "沈阳", "青岛",
          "厦门", "昆明", "宁波", "合肥", "福州", "南昌", "济南", "太原"]

def extract_city_from_query(query: str) -> str:
    for city in CITIES:
        if city in query:
            return city
    return None

def handle_driving_route(origin: str, destination: str, origin_loc: str, dest_loc: str) -> str:
    """驾车路线规划"""
    route = amap.plan_driving(origin_loc, dest_loc)
    if route:
        return f"【驾车路线】\n从「{origin}」到「{destination}」\n距离：{route['distance_km']}公里\n预计时间：{int(route['duration_min'])}分钟"
    else:
        return f"抱歉，无法规划从{origin}到{destination}的路线"

def handle_transit_query(query: str, origin_loc: str, dest_loc: str, city: str) -> str:
    """处理公交/地铁路线规划（详细版）"""
    route = amap.plan_transit(origin_loc, dest_loc, city)
    if route:
        steps = route.get("steps", [])
        if steps:
            steps_text = "\n".join(steps)
            return f"【公交/地铁路线】\n距离：{route['distance_km']}公里\n预计时间：{int(route['duration_min'])}分钟\n\n换乘方案：\n{steps_text}"
        else:
            return f"【公交/地铁路线】\n距离：{route['distance_km']}公里\n预计时间：{int(route['duration_min'])}分钟\n\n未获取到详细换乘信息，请使用高德地图APP查询"
    return None

def handle_route_query(query: str) -> str:
    """处理路线规划请求（智能选择驾车或公交）"""
    if "到" not in query:
        return None

    parts = query.split("到")
    origin = parts[0].replace("从", "").replace("怎么去", "").replace("怎么走", "").replace("路线", "").strip()
    destination = parts[1].replace("怎么走", "").replace("路线", "").strip()

    if not origin or not destination:
        return None

    city = extract_city_from_query(query)
    if not city:
        city = "北京"

    print(f"[高德] 路线规划: {origin} -> {destination}")
    origin_loc = amap.geocode(origin)
    dest_loc = amap.geocode(destination)

    if not origin_loc:
        return f"抱歉，找不到起点「{origin}」的位置信息"
    if not dest_loc:
        return f"抱歉，找不到终点「{destination}」的位置信息"

    # 判断是查驾车还是公交/地铁
    if any(kw in query for kw in ["公交", "地铁", "坐车", "公共交通"]):
        result = handle_transit_query(query, origin_loc, dest_loc, city)
        if result:
            return result
        else:
            return handle_driving_route(origin, destination, origin_loc, dest_loc)
    else:
        return handle_driving_route(origin, destination, origin_loc, dest_loc)

def get_quick_response(query: str) -> tuple:
    """
    快速响应：如果问题能被高德 API 直接回答，返回 (答案, True)
    否则返回 (None, False)，走原有的 LLM 流程
    """
    # 天气查询（使用完整版：当前+预报）
    if "天气" in query:
        city = extract_city_from_query(query)
        if city:
            result = amap.get_weather_complete(city)
            if result:
                return (result, True)

    # 美食查询
    if any(kw in query for kw in ["美食", "好吃", "餐厅"]):
        city = extract_city_from_query(query)
        if city:
            keyword = "火锅" if "火锅" in query else "美食"
            results = amap.search_poi(keyword, city, limit=3)
            if results:
                reply = f"【{city}{keyword}推荐】\n"
                for i, r in enumerate(results, 1):
                    reply += f"{i}. {r['name']}\n"
                    if r.get('address'):
                        reply += f"   地址：{r['address']}\n"
                return (reply, True)

    # 路线规划
    route_result = handle_route_query(query)
    if route_result:
        return (route_result, True)

    return (None, False)

# ============================================================
# 🤖 DigitalHumanAgent 主类
# ============================================================
class DigitalHumanAgent:

    ALLOWED_MODES = {
        "chat", "tts", "avatar", "digital_human", "realtime", "live"
    }

    def __init__(self):
        self.name = "digitalhuman_agent"
        self.current_digital_human = "xiaozhi"

    def set_digital_human(self, human_id: str) -> bool:
        if human_id in DIGITAL_HUMANS_CONFIG:
            self.current_digital_human = human_id
            print(f"[DIGITALHUMAN-AGENT] 切换到形象: {human_id}")
            return True
        return False

    def get_current_config(self) -> dict:
        return DIGITAL_HUMANS_CONFIG.get(self.current_digital_human, DIGITAL_HUMANS_CONFIG["xiaozhi"])

    def get_available_digital_humans(self) -> list:
        return [
            {
                "id": human_id,
                "name": config["name"],
                "avatar": config["avatar"],
                "description": config["description"]
            }
            for human_id, config in DIGITAL_HUMANS_CONFIG.items()
        ]

    # =====================================================
    # TTS 调用
    # =====================================================
    def call_tts(self, text: str, config: dict) -> Optional[str]:
        tts_config = config.get("tts", {})
        provider = tts_config.get("provider", "xtts")
        speaker_wav = tts_config.get("speaker_wav")

        if provider == "xtts" and speaker_wav and os.path.exists(speaker_wav):
            try:
                response = requests.post(
                    "http://localhost:8003/tts",
                    json={
                        "text": text,
                        "language": tts_config.get("language", "zh"),
                        "speaker_wav": speaker_wav
                    },
                    timeout=60
                )
                if response.status_code == 200:
                    result = response.json()
                    return f"http://localhost:8003{result.get('audio_url')}"
            except Exception as e:
                print(f"[TTS] 调用失败: {e}")
        return None

    # =====================================================
    # MAIN ENTRY
    # =====================================================
    def run(self, user_input: str, context: Dict[str, Any] = None):
        context = context or {}
        digital_human_id = context.get("digital_human_id", self.current_digital_human)
        user_id = context.get("user_id", "default")
        self.set_digital_human(digital_human_id)
        config = self.get_current_config()

        llm_config = config.get("llm", {})
        system_prompt = llm_config.get("system_prompt", "你是智能客服助手")

        print(f"[DIGITALHUMAN-AGENT] 形象: {config['name']}, 输入: {user_input[:50]}")

        try:
            # 优先尝试高德快速响应
            quick_reply, used_amap = get_quick_response(user_input)

            if used_amap:
                reply = quick_reply
                print(f"[高德] 快速响应，跳过 LLM")
                # 高德响应也保存到记忆
                save_conversation_to_memory(user_id, user_input, reply)
            else:
                # 走 LLM 流程（包含联网搜索 + 记忆）
                reply = smart_call_llm(system_prompt, user_input, config['name'], user_id)

            # TTS 合成
            audio_url = self.call_tts(reply, config)

            return {
                "success": True,
                "mode": "digital_human",
                "result": reply,
                "audio_url": audio_url,
                "llm_provider": current_llm_provider,
                "digital_human": {
                    "id": config["id"],
                    "name": config["name"],
                    "avatar": config["avatar"],
                    "description": config["description"]
                }
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "trace": traceback.format_exc()
            }

# ====================================================
# 单例实例
# ====================================================
digitalhuman_agent = DigitalHumanAgent()
