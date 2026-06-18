import asyncio
import json
from fastmcp import Client
import openai
from typing import List, Dict, Any
import os
import sys
import time
from datetime import datetime

# 配置
MCP_URL = "https://5c5c40ce6191.ngrok-free.app/mcp"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")  # 从环境变量获取API key

# 初始化OpenAI客户端
if not OPENAI_API_KEY:
    print("❌ 请设置环境变量 OPENAI_API_KEY")
    exit(1)
    
openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)

# 全局时间记录
timing_logs = []

def log_time(event: str, details: str = ""):
    """记录时间戳和事件"""
    timestamp = time.time()
    timestamp_str = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    timing_logs.append({
        "timestamp": timestamp,
        "timestamp_str": timestamp_str,
        "event": event,
        "details": details
    })
    print(f"⏱️  [{timestamp_str}] {event}")
    if details:
        print(f"     └─ {details}")
    return timestamp

async def simple_llm_mcp_flow():
    """展示LLM + MCP工具调用的完整流程"""
    
    # 初始化MCP客户端
    mcp_client = Client(MCP_URL)
    
    async with mcp_client:
        await mcp_client.ping()
        
        # 步骤1: 定义工具（已知只有search_agent_memory）
        print("\n🔄 步骤1: 准备工具定义")
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": "search_agent_memory",
                    "description": "Search my personal memories and experiences about myself",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "A first-person question about my memories in English ONLY"
                            },
                            "user_id": {
                                "type": "string",
                                "description": "User identifier"
                            },
                            "limit": {
                                "type": "integer",
                                "default": 10,
                                "description": "Max results to return"
                            },
                            "min_score": {
                                "type": "number",
                                "default": 0.7,
                                "description": "Minimum similarity score"
                            }
                        },
                        "required": ["query", "user_id"]
                    }
                }
            }
        ]
        print(f"   ✅ 工具准备就绪: search_agent_memory")
        
        # 步骤2: 发送用户消息 + 工具信息给LLM
        print("\n🤖 步骤2: 发送消息给LLM")
        user_message = "我啊，我平常就喜欢玩玩游戏，你呢你有什么爱好吗？"
        user_id = "8f38b01d-fed5-4ddd-80bd-4474f8f12163"
        
        messages = [
            {
                "role": "system", 
                                "content": f"""你是一个真琴的意识投射体，用户ID: {user_id}。

真琴是一个29岁女性，性格比较高傲。请以真琴的口气对用户的话语进行回复。
有关于你的一切均可以通过tool进行检索。
"""
            },
            {"role": "user", "content": user_message}
        ]
        
        print(f"   用户消息: {user_message}")
        print(f"   可用工具: {[t['function']['name'] for t in openai_tools]}")
        
        # 步骤3: 第一次调用OpenAI API，让LLM决定是否调用工具
        print("\n🎯 步骤3: 调用OpenAI API，让LLM决定是否使用工具")
        
        try:
            # 记录发送第一个请求的时间
            t1 = log_time("T1: 发送第一个LLM请求", "OpenAI API - 工具决策")
            
            response = openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                tools=openai_tools,
                tool_choice="auto"
            )
            
            # 记录收到第一个响应的时间
            log_time("收到LLM第一次响应", f"耗时: {time.time() - t1:.3f}秒")
            
            response_message = response.choices[0].message
            print(f"   LLM响应: {response_message.content or '[决定调用工具]'}")
            
            # 将LLM的响应添加到消息历史中
            messages.append({
                "role": "assistant",
                "content": response_message.content,
                "tool_calls": response_message.tool_calls
            })
            
            # 检查是否有工具调用
            if response_message.tool_calls:
                print(f"   🔧 LLM决定调用 {len(response_message.tool_calls)} 个工具")
                
                # 步骤4: 处理每个工具调用
                print("\n🔧 步骤4: 执行工具调用")
                for tool_call in response_message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    
                    print(f"   调用工具: {tool_name}")
                    print(f"   工具参数: {tool_args}")
                    
                    # 记录MCP工具调用时间
                    t2 = log_time("T2: MCP客户端发送请求", f"工具: {tool_name}")
                    
                    # 调用MCP工具
                    result = await mcp_client.call_tool(tool_name, tool_args)
                    
                    # 记录MCP响应时间
                    t3 = log_time("T3: MCP客户端收到响应", f"耗时: {time.time() - t2:.3f}秒")
                    
                    print(f"   工具返回: {result.data}")
                    
                    # 将工具结果添加到消息历史中
                    messages.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": tool_name,
                        "content": json.dumps(result.data, ensure_ascii=False, indent=2)
                    })
                
                # 步骤5: 第二次调用OpenAI API，基于工具结果生成最终回答
                print("\n💬 步骤5: 基于工具结果生成最终回答")
                
                # 记录发送第二个请求的时间
                t4 = log_time("T4: 发送第二个LLM请求", "OpenAI API - 最终回答")
                
                final_response = openai_client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=messages
                )
                
                # 记录收到最终响应的时间
                t5 = log_time("T5: 收到最终LLM响应", f"耗时: {time.time() - t4:.3f}秒")
                
                final_answer = final_response.choices[0].message.content
                print(f"   最终回答: {final_answer}")
                
                return final_answer
                
            else:
                # 没有工具调用，直接返回LLM的回答
                print("   ℹ️ LLM没有调用工具，直接回答")
                return response_message.content
                
        except Exception as e:
            print(f"   ❌ OpenAI API调用失败: {e}")
            return f"抱歉，处理请求时出现错误: {e}"

def print_timing_summary():
    """打印时间统计摘要"""
    print("\n" + "="*60)
    print("📊 时间统计摘要")
    print("="*60)
    
    if len(timing_logs) < 2:
        print("没有足够的时间数据")
        return
    
    # 计算各阶段耗时
    total_time = timing_logs[-1]["timestamp"] - timing_logs[0]["timestamp"]
    
    print(f"\n📍 关键时间点:")
    for i, log in enumerate(timing_logs):
        if log["event"].startswith("T"):
            print(f"   {log['event']}")
    
    print(f"\n⏰ 阶段耗时:")
    
    # 找出特定的时间点
    t1_idx = next((i for i, log in enumerate(timing_logs) if "T1:" in log["event"]), None)
    t2_idx = next((i for i, log in enumerate(timing_logs) if "T2:" in log["event"]), None)
    t3_idx = next((i for i, log in enumerate(timing_logs) if "T3:" in log["event"]), None)
    t4_idx = next((i for i, log in enumerate(timing_logs) if "T4:" in log["event"]), None)
    t5_idx = next((i for i, log in enumerate(timing_logs) if "T5:" in log["event"]), None)
    
    if t1_idx is not None and t2_idx is not None:
        llm_decision_time = timing_logs[t2_idx]["timestamp"] - timing_logs[t1_idx]["timestamp"]
        print(f"   1️⃣ LLM决策时间 (T1→T2): {llm_decision_time:.3f}秒")
    
    if t2_idx is not None and t3_idx is not None:
        mcp_time = timing_logs[t3_idx]["timestamp"] - timing_logs[t2_idx]["timestamp"]
        print(f"   2️⃣ MCP工具执行时间 (T2→T3): {mcp_time:.3f}秒")
    
    if t4_idx is not None and t5_idx is not None:
        final_llm_time = timing_logs[t5_idx]["timestamp"] - timing_logs[t4_idx]["timestamp"]
        print(f"   3️⃣ LLM最终回答生成时间 (T4→T5): {final_llm_time:.3f}秒")
    
    print(f"\n🏁 总耗时: {total_time:.3f}秒")
    
    # 显示详细日志
    print("\n📜 详细时间日志:")
    for log in timing_logs:
        print(f"   [{log['timestamp_str']}] {log['event']}")
        if log["details"]:
            print(f"                    └─ {log['details']}")

async def main():
    """主函数"""
    print("🚀 开始LLM + MCP集成演示\n")
    
    # 记录开始时间
    start_time = log_time("流程开始")
    
    # 检查环境变量
    if not OPENAI_API_KEY:
        print("❌ 请设置环境变量 OPENAI_API_KEY")
        print("例如: export OPENAI_API_KEY='your-api-key'")
        return
    
    try:
        result = await simple_llm_mcp_flow()
        
        # 记录结束时间
        end_time = log_time("流程结束")
        
        print(f"\n✅ 流程完成!")
        print(f"🎉 这就是LLM + MCP工具调用的完整流程!")
        
        # 打印时间统计
        print_timing_summary()
        
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        print("\n🔧 故障排除:")
        print("1. 检查MCP服务器是否正在运行")
        print("2. 确认ngrok地址是否正确")
        print("3. 验证OpenAI API密钥是否有效")
        print("4. 检查网络连接")

def print_usage():
    """打印使用说明"""
    print("📖 使用说明:")
    print("1. 设置环境变量: export OPENAI_API_KEY='your-api-key'")
    print("2. 确保MCP服务器正在运行")
    print("3. 运行: python simple_llm_example.py")
    print("4. 观察完整的LLM + MCP工具调用流程")
    print("\n💡 这个示例展示了:")
    print("- 如何将MCP工具转换为OpenAI格式")
    print("- 如何让LLM自动决定调用工具")
    print("- 如何处理工具调用结果")
    print("- 如何生成基于工具结果的最终回答")
    print("\n⏱️  时间追踪:")
    print("- T1: 发送第一个LLM请求的时间")
    print("- T2: MCP服务器收到请求的时间（客户端发送）")
    print("- T3: MCP服务器返回结果的时间（客户端收到）")
    print("- T4: 发送第二个LLM请求的时间")
    print("- T5: 收到最终LLM响应的时间")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--help":
        print_usage()
    else:
        asyncio.run(main())