# Tool Return Format Documentation

This document provides detailed examples of return structures for each tool in the Makoto system.

## 1. Weather Tool (`get_weather`)

### Current Weather
```json
{
  "tool_results_map": {
    "get_weather": {
      "city": "Beijing",
      "weather": "晴朗",
      "temperature": 25.5,
      "humidity": 45,
      "wind_speed": 3.2,
      "description": "今天天气晴朗，适合外出"
    }
  },
  "summary_so_far": "北京的天气是晴朗，温度为25.5°C，湿度45%，风速3.2m/s"
}
```

### Weather Forecast
```json
{
  "tool_results_map": {
    "get_weather": {
      "city": "Shanghai",
      "forecast": [
        {
          "day": 1,
          "date": "2024-01-20",
          "weather": "多云",
          "temperature_high": 18,
          "temperature_low": 12,
          "precipitation_chance": 20
        },
        {
          "day": 2,
          "date": "2024-01-21",
          "weather": "小雨",
          "temperature_high": 16,
          "temperature_low": 10,
          "precipitation_chance": 80
        }
      ]
    }
  },
  "summary_so_far": "上海未来两天天气预报：明天多云，18-12°C；后天小雨，16-10°C"
}
```

## 2. Music Tool (`play_music`)

### Play Music
```json
{
  "tool_results_map": {
    "play_music": {
      "status": "播放中",
      "track": "晴天",
      "artist": "周杰伦",
      "album": "叶惠美",
      "duration": "4:29",
      "message": "正在播放 周杰伦 - 晴天"
    }
  },
  "summary_so_far": "已为您播放音乐：周杰伦 - 晴天（叶惠美）"
}
```

### Stop Music
```json
{
  "tool_results_map": {
    "play_music": {
      "status": "已停止",
      "message": "音乐播放已停止"
    }
  },
  "summary_so_far": "音乐播放已停止"
}
```

## 3. Email Tool (`draft_email`)

### Draft Email
```json
{
  "tool_results_map": {
    "draft_email": {
      "subject": "会议提醒：明天下午3点产品讨论会",
      "to": "team@company.com",
      "cc": ["manager@company.com"],
      "draft": "各位同事好，\n\n提醒大家明天下午3点在会议室A有产品讨论会。\n请准备好相关资料。\n\n谢谢！",
      "status": "草稿已创建",
      "draft_id": "draft_123456"
    }
  },
  "summary_so_far": "已为您创建邮件草稿：会议提醒（收件人：team@company.com）"
}
```

## 4. Homework Help Tool (`homework_help`)

### Math Problem
```json
{
  "tool_results_map": {
    "homework_help": {
      "subject": "数学",
      "problem": "求解方程：2x + 5 = 13",
      "solution": {
        "steps": [
          "1. 将方程重写：2x + 5 = 13",
          "2. 两边同时减5：2x = 8",
          "3. 两边同时除以2：x = 4"
        ],
        "answer": "x = 4",
        "explanation": "通过移项和化简，得出x的值为4"
      }
    }
  },
  "summary_so_far": "数学题解答：方程2x + 5 = 13的解为x = 4"
}
```

## 5. Web Search Tool (`web_search`)

### Search Results
```json
{
  "tool_results_map": {
    "web_search": {
      "query": "React hooks 最佳实践",
      "results": [
        {
          "title": "React Hooks 完整指南",
          "url": "https://example.com/react-hooks-guide",
          "snippet": "深入了解 React Hooks 的使用方法和最佳实践...",
          "source": "React 官方文档"
        },
        {
          "title": "10个React Hooks使用技巧",
          "url": "https://blog.example.com/hooks-tips",
          "snippet": "本文介绍10个实用的React Hooks技巧...",
          "source": "技术博客"
        }
      ],
      "total_results": 1250,
      "search_time": 0.32
    }
  },
  "summary_so_far": "搜索"React hooks 最佳实践"找到1250个结果，包括官方文档和技术博客的相关内容"
}
```

## 6. Multiple Tools (Fan-out)

When multiple tools are executed together:

```json
{
  "tool_results_map": {
    "get_weather": {
      "city": "Beijing",
      "weather": "晴朗",
      "temperature": 25.5
    },
    "play_music": {
      "status": "播放中",
      "track": "晴天",
      "artist": "周杰伦",
      "message": "正在播放 周杰伦 - 晴天"
    }
  },
  "summary_so_far": "北京的天气是晴朗，温度为25.5°C。已为您播放音乐：周杰伦 - 晴天"
}
```

## Error Response Format

When a tool encounters an error:

```json
{
  "error": "无法获取天气信息：网络连接超时",
  "tool_name": "get_weather",
  "error_code": "NETWORK_TIMEOUT",
  "retry_possible": true
}
```

## Key Fields Explanation

- **tool_results_map**: Contains the raw tool output indexed by tool name
- **summary_so_far**: Human-readable summary in Chinese
- **status**: Current state of the tool execution
- **message**: User-friendly message about the action taken
- **error**: Error description when tool fails
- **result-specific fields**: Each tool has its own domain-specific fields