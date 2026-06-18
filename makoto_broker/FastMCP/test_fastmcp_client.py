from fastmcp import Client
import asyncio

# MCP 通过 ngrok 暴露的公网地址
MCP_URL = "https://5c5c40ce6191.ngrok-free.app/mcp"

async def main():
    client = Client(MCP_URL)
    
    # 使用 async with 管理连接生命周期
    async with client:
        # 检查服务器连接
        await client.ping()
        
        # 列出可用的工具
        tools = await client.list_tools()
        print("可用的工具:", tools)
        
        # 如果有工具，可以直接调用
        if tools:
            # 假设有一个查询memory的工具
            for tool in tools:
                print(f"工具名称: {tool.name}")
                print(f"工具描述: {tool.description}")
                
                # 根据实际工具调用，比如：
                if "memory" in tool.name.lower():
                    result = await client.call_tool(
                        tool.name, 
                        {"user_id": "3b450e66-7bae-49c5-ad12-9bf04c9d30b8"}
                    )
                    print("工具调用结果:", result)
        
        # 列出可用的资源
        resources = await client.list_resources()
        print("可用的资源:", resources)
        
        # 列出可用的提示
        prompts = await client.list_prompts()
        print("可用的提示:", prompts)

if __name__ == "__main__":
    asyncio.run(main())