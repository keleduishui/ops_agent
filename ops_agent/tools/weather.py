"""天气工具：查今天/明天的天气。

外部 API 用 wttr.in，免 key。日期用枚举参数传入，不让模型自己推算；
请求失败返回字符串而不是抛异常，避免中断整个 agent 循环。
"""

from urllib.parse import quote

import requests
from langchain_core.tools import tool

# wttr.in 返回的是 WWO 天气代码，需要自己映射
WWO = {
    113: "晴",
    116: "多云",
    119: "阴",
    122: "阴天",
    143: "薄雾",
    176: "局部有雨",
    200: "雷暴",
    248: "雾",
    296: "小雨",
    302: "中雨",
    308: "大雨",
    326: "小雪",
    332: "中雪",
    338: "大雪",
    353: "小阵雨",
    356: "中到大阵雨",
    386: "雷阵雨",
}


@tool
def get_weather(city: str, when: str = "today") -> str:
    """查询指定城市今天或明天的天气。city 用中文城市名，when 取 today 或 tomorrow。"""
    idx = 1 if when == "tomorrow" else 0

    try:
        r = requests.get(f"https://wttr.in/{quote(city)}?format=j1", timeout=15)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        return f"天气查询失败：{type(e).__name__}"

    day = data["weather"][idx]  # weather[0] 今天，[1] 明天
    code = int(day["hourly"][4]["weatherCode"])
    desc = WWO.get(code, f"天气代码{code}")

    return (
        f"{city}{'明天' if idx else '今天'}{desc}，"
        f"最高 {day['maxtempC']}°C，最低 {day['mintempC']}°C"
    )


TOOLS = [get_weather]
