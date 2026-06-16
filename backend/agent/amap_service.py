# backend/agent/amap_service.py
"""
高德地图 API 服务封装
从 .env 文件读取 API Key
支持全国各城市公交/地铁详细换乘信息、天气查询
"""

import os
import requests
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv(os.path.join(os.path.dirname(__file__), '../../.env'))

class AMapService:
    """高德地图服务类"""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("AMAP_API_KEY", "")
        if not self.api_key:
            print("[高德] 警告: AMAP_API_KEY 未设置")
        self.base_url = "https://restapi.amap.com/v3"

        # 各API端点
        self.geo_url = f"{self.base_url}/geocode/geo"
        self.regeo_url = f"{self.base_url}/geocode/regeo"
        self.weather_url = f"{self.base_url}/weather/weatherInfo"
        self.place_url = f"{self.base_url}/place/text"
        self.around_url = f"{self.base_url}/place/around"
        self.direction_url = f"{self.base_url}/direction/driving"
        self.bus_url = f"{self.base_url}/direction/transit/integrated"
        self.inputtips_url = f"{self.base_url}/assistant/inputtips"
        self.district_url = f"{self.base_url}/config/district"
        self.ip_url = f"{self.base_url}/ip"
        self.distance_url = f"{self.base_url}/distance"

    # ============================================================
    # 安全类型转换函数
    # ============================================================
    def _safe_int(self, value, default=0):
        """安全转换为整数"""
        if value is None:
            return default
        try:
            return int(value)
        except (ValueError, TypeError):
            return default

    def _safe_str(self, value, default=""):
        """安全转换为字符串"""
        if value is None:
            return default
        return str(value)

    # ============================================================
    # 常用城市adcode映射（用于天气查询）
    # ============================================================
    CITY_ADCODE = {
        "北京": "110000", "上海": "310000", "广州": "440100", "深圳": "440300",
        "杭州": "330100", "成都": "510100", "重庆": "500000", "武汉": "420100",
        "西安": "610100", "南京": "320100", "天津": "120000", "苏州": "320500",
        "长沙": "430100", "郑州": "410100", "沈阳": "210100", "青岛": "370200",
        "厦门": "350200", "昆明": "530100", "宁波": "330200", "合肥": "340100",
        "福州": "350100", "南昌": "360100", "济南": "370100", "太原": "140100",
        "石家庄": "130100", "哈尔滨": "230100", "长春": "220100", "贵阳": "520100",
        "兰州": "620100", "南宁": "450100", "呼和浩特": "150100", "乌鲁木齐": "650100",
        "海口": "460100", "银川": "640100", "西宁": "630100", "拉萨": "540100",
        "大连": "210200", "无锡": "320200", "佛山": "440600", "东莞": "441900",
    }

    # ============================================================
    # 1. 地理编码 API (地址→经纬度)
    # ============================================================
    def geocode(self, address: str, city: str = None) -> Optional[str]:
        """地址转经纬度，返回"经度,纬度"格式"""
        if not self.api_key:
            return None

        params = {"key": self.api_key, "address": address}
        if city:
            params["city"] = city

        try:
            resp = requests.get(self.geo_url, params=params, timeout=5)
            data = resp.json()
            if data.get("status") == "1" and data.get("geocodes"):
                return data["geocodes"][0].get("location")
        except Exception as e:
            print(f"[高德] 地理编码失败: {e}")
        return None

    # ============================================================
    # 2. 逆地理编码 API (经纬度→地址)
    # ============================================================
    def regeocode(self, location: str) -> Optional[str]:
        """经纬度转地址"""
        if not self.api_key:
            return None

        params = {"key": self.api_key, "location": location}

        try:
            resp = requests.get(self.regeo_url, params=params, timeout=5)
            data = resp.json()
            if data.get("status") == "1":
                regeocode = data.get("regeocode", {})
                return regeocode.get("formatted_address")
        except Exception as e:
            print(f"[高德] 逆地理编码失败: {e}")
        return None

    # ============================================================
    # 3. 天气查询 API（同时返回当前天气和未来预报）
    # ============================================================
    def get_weather_complete(self, city: str) -> Optional[str]:
        """
        一次性获取当前天气 + 未来天气预报
        合并返回给用户
        """
        if not self.api_key:
            return None

        # 获取城市adcode
        adcode = self.CITY_ADCODE.get(city, city)
        
        result_parts = []
        
        # 1. 获取实时天气 (extensions=base)
        live_params = {
            "key": self.api_key,
            "city": adcode,
            "extensions": "base",
            "output": "JSON"
        }
        
        # 2. 获取预报天气 (extensions=all)
        forecast_params = {
            "key": self.api_key,
            "city": adcode,
            "extensions": "all",
            "output": "JSON"
        }
        
        try:
            # 并发请求，提高效率
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                live_future = executor.submit(requests.get, self.weather_url, params=live_params, timeout=5)
                forecast_future = executor.submit(requests.get, self.weather_url, params=forecast_params, timeout=5)
                
                live_resp = live_future.result()
                forecast_resp = forecast_future.result()
            
            live_data = live_resp.json()
            forecast_data = forecast_resp.json()
            
            # 解析实时天气
            if live_data.get("status") == "1" and live_data.get("lives"):
                live = live_data["lives"][0]
                city_name = live.get("city", city)
                result_parts.append(f"【{city_name}当前天气】")
                result_parts.append(f"{live.get('weather')}，温度{live.get('temperature')}°C，{live.get('winddirection')}{live.get('windpower')}级，湿度{live.get('humidity')}%")
            
            # 解析预报天气
            if forecast_data.get("status") == "1" and forecast_data.get("forecasts"):
                forecast = forecast_data["forecasts"][0]
                city_name = forecast.get("city", city)
                casts = forecast.get("casts", [])
                
                if casts:
                    result_parts.append(f"\n【{city_name}未来天气预报】")
                    for cast in casts[:4]:  # 未来3-4天
                        date = cast.get("date", "")
                        dayweather = cast.get("dayweather", "")
                        nightweather = cast.get("nightweather", "")
                        daytemp = cast.get("daytemp", "")
                        nighttemp = cast.get("nighttemp", "")
                        result_parts.append(f"{date}: 白天{dayweather} {daytemp}°C，晚上{nightweather} {nighttemp}°C")
            
            if result_parts:
                return "\n".join(result_parts)
            
            return None
            
        except Exception as e:
            print(f"[高德] 天气查询失败: {e}")
            return None

    # ============================================================
    # 4. 关键字搜索 API (POI搜索)
    # ============================================================
    def search_poi(self, keywords: str, city: str = None, limit: int = 5) -> List[Dict]:
        """搜索POI（美食、景点）"""
        if not self.api_key:
            return []

        params = {"key": self.api_key, "keywords": keywords, "offset": limit, "page": 1}
        if city:
            params["city"] = city

        try:
            resp = requests.get(self.place_url, params=params, timeout=5)
            data = resp.json()

            results = []
            if data.get("status") == "1":
                for poi in data.get("pois", [])[:limit]:
                    results.append({
                        "name": poi.get("name", ""),
                        "address": poi.get("address", ""),
                        "distance": poi.get("distance", "")
                    })
            return results
        except Exception as e:
            print(f"[高德] POI搜索失败: {e}")
            return []

    # ============================================================
    # 5. 周边搜索 API
    # ============================================================
    def search_around(self, location: str, keywords: str = None, radius: int = 1000, limit: int = 5) -> List[Dict]:
        """周边搜索"""
        if not self.api_key:
            return []

        params = {"key": self.api_key, "location": location, "radius": radius, "offset": limit}
        if keywords:
            params["keywords"] = keywords

        try:
            resp = requests.get(self.around_url, params=params, timeout=5)
            data = resp.json()

            results = []
            if data.get("status") == "1":
                for poi in data.get("pois", [])[:limit]:
                    results.append({
                        "name": poi.get("name", ""),
                        "address": poi.get("address", ""),
                        "distance": poi.get("distance", "")
                    })
            return results
        except Exception as e:
            print(f"[高德] 周边搜索失败: {e}")
            return []

    # ============================================================
    # 6. 驾车路线规划 API
    # ============================================================
    def plan_driving(self, origin: str, destination: str) -> Optional[Dict]:
        """驾车路线规划"""
        if not self.api_key:
            return None

        params = {"key": self.api_key, "origin": origin, "destination": destination}

        try:
            resp = requests.get(self.direction_url, params=params, timeout=10)
            data = resp.json()

            if data.get("status") == "1":
                paths = data.get("route", {}).get("paths", [])
                if paths:
                    p = paths[0]
                    dist = self._safe_int(p.get("distance"))
                    dur = self._safe_int(p.get("duration"))
                    return {"distance_km": round(dist / 1000, 1), "duration_min": round(dur / 60, 0)}
        except Exception as e:
            print(f"[高德] 驾车路线规划失败: {e}")
        return None

    # ============================================================
    # 7. 公交/地铁路线规划 API（详细换乘信息，支持全国城市）
    # ============================================================
    def plan_transit(self, origin: str, destination: str, city: str = None) -> Optional[Dict]:
        """
        公交/地铁路线规划，返回详细换乘信息
        支持全国所有城市，通过 city 参数指定城市
        """
        if not self.api_key:
            return None

        params = {
            "key": self.api_key,
            "origin": origin,
            "destination": destination,
            "city": self._safe_str(city, "北京"),
            "extensions": "all",
            "strategy": 0
        }

        try:
            resp = requests.get(self.bus_url, params=params, timeout=15)
            data = resp.json()

            if data.get("status") != "1":
                print(f"[高德] 公交API请求失败: {data.get('info', '未知错误')}")
                return None

            route = data.get("route", {})
            transits = route.get("transits", [])
            if not transits:
                print("[高德] 未找到任何公交/地铁路线方案")
                return None

            transit = transits[0]
            
            distance = self._safe_int(transit.get("distance"))
            duration = self._safe_int(transit.get("duration"))
            walking_distance = self._safe_int(transit.get("walking_distance"))
            
            segments = transit.get("segments", [])
            steps = []
            step_num = 1
            
            for seg in segments:
                # 步行信息
                walking = seg.get("walking", {})
                if walking and isinstance(walking, dict):
                    walk_dist = self._safe_int(walking.get("distance"))
                    if walk_dist > 0:
                        walk_instruction = walking.get("instruction", "")
                        if walk_instruction:
                            steps.append(f"{step_num}. {walk_instruction}（约{walk_dist}米）")
                        else:
                            steps.append(f"{step_num}. 步行约{walk_dist}米")
                        step_num += 1
                
                # 公交/地铁信息
                bus = seg.get("bus", {})
                if bus and isinstance(bus, dict):
                    bus_lines = bus.get("buslines", [])
                    if isinstance(bus_lines, list):
                        for bl in bus_lines:
                            if not isinstance(bl, dict):
                                continue
                            
                            line_name = self._safe_str(bl.get("name"))
                            if not line_name:
                                continue
                            
                            start_stop = ""
                            end_stop = ""
                            via_num = 0
                            bl_duration = 0
                            
                            departure = bl.get("departure_stop")
                            if departure and isinstance(departure, dict):
                                start_stop = self._safe_str(departure.get("name"))
                            
                            arrival = bl.get("arrival_stop")
                            if arrival and isinstance(arrival, dict):
                                end_stop = self._safe_str(arrival.get("name"))
                            
                            via_num = self._safe_int(bl.get("via_num"))
                            bl_duration = self._safe_int(bl.get("duration"))
                            
                            if "地铁" in line_name or "号线" in line_name:
                                line_display = f"地铁{line_name}"
                            elif "路" in line_name:
                                line_display = line_name
                            else:
                                line_display = line_name
                            
                            steps.append(f"{step_num}. 乘坐{line_display}")
                            if start_stop:
                                steps.append(f"   从「{start_stop}」上车")
                            if end_stop:
                                steps.append(f"   到「{end_stop}」下车")
                            if via_num > 0:
                                steps.append(f"   途经{via_num}站")
                            if bl_duration > 0:
                                steps.append(f"   约{bl_duration // 60}分钟")
                            step_num += 1
                
                # 出入口信息
                entrance = seg.get("entrance", {})
                if entrance and isinstance(entrance, dict):
                    entrance_name = entrance.get("name", "")
                    if entrance_name:
                        steps.append(f"   从「{entrance_name}」进入")
                
                exit_info = seg.get("exit", {})
                if exit_info and isinstance(exit_info, dict):
                    exit_name = exit_info.get("name", "")
                    if exit_name:
                        steps.append(f"   从「{exit_name}」出站")
            
            return {
                "distance_km": round(distance / 1000, 1),
                "duration_min": duration // 60,
                "walking_distance": walking_distance,
                "steps": steps,
                "city": city
            }
            
        except Exception as e:
            print(f"[高德] 公交路线规划失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    # ============================================================
    # 8. IP定位 API
    # ============================================================
    def get_ip_location(self, ip: str = None) -> Optional[Dict]:
        """IP定位，获取城市信息"""
        if not self.api_key:
            return None

        params = {"key": self.api_key}
        if ip:
            params["ip"] = ip

        try:
            resp = requests.get(self.ip_url, params=params, timeout=5)
            data = resp.json()
            if data.get("status") == "1":
                return {
                    "province": data.get("province", ""),
                    "city": data.get("city", ""),
                    "adcode": data.get("adcode", "")
                }
        except Exception as e:
            print(f"[高德] IP定位失败: {e}")
        return None

    # ============================================================
    # 9. 输入提示 API
    # ============================================================
    def inputtips(self, keywords: str, city: str = None, limit: int = 5) -> List[Dict]:
        """输入提示：根据关键词返回建议的POI"""
        if not self.api_key:
            return []

        params = {"key": self.api_key, "keywords": keywords, "offset": limit}
        if city:
            params["city"] = city

        try:
            resp = requests.get(self.inputtips_url, params=params, timeout=5)
            data = resp.json()

            results = []
            if data.get("status") == "1":
                for tip in data.get("tips", [])[:limit]:
                    results.append({
                        "name": tip.get("name", ""),
                        "address": tip.get("address", ""),
                        "location": tip.get("location", "")
                    })
            return results
        except Exception as e:
            print(f"[高德] 输入提示失败: {e}")
            return []


# ============================================================
# 单例实例
# ============================================================
_amap_instance = None

def get_amap_service() -> AMapService:
    """获取高德服务实例（单例）"""
    global _amap_instance
    if _amap_instance is None:
        _amap_instance = AMapService()
    return _amap_instance
