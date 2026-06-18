#!/usr/bin/env python3
"""
Simple Test using requests library
使用requests库的简单测试
"""

import json
import requests
from datetime import datetime, timezone
import os

# 测试配置
BROKER_URL = "http://localhost:8080"
TEST_USER_ID = "3b450e66-7bae-49c5-ad12-9bf04c9d30b8"

def load_conversation_data(file_number):
    """加载对话数据文件"""
    file_path = f"/Users/jieye/Memory/container/core/Memory_Generation/test_data/conversations_{file_number}.json"
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"❌ File not found: {file_path}")
        return None
    except Exception as e:
        print(f"❌ Error loading file: {e}")
        return None

def test_with_requests():
    """使用requests库测试"""
    
    print("🧪 Testing with requests library...")
    print("=" * 40)
    
    # 1. 测试broker健康状态
    print("1. 🔍 Testing Broker Health...")
    try:
        response = requests.get(f"{BROKER_URL}/broker/health", timeout=10)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print(f"✅ Broker healthy: {response.json()}")
        else:
            print(f"❌ Broker issue: {response.text}")
            return
    except Exception as e:
        print(f"❌ Error: {e}")
        return
    
    # 2. 测试对话路由 - 发送多个对话文件
    print("\n2. 🚀 Testing Conversation Routing with multiple files...")
    
    for file_num in range(1, 5):  # 从1到4
        print(f"\n📁 Processing conversations_{file_num}.json...")
        conversations = load_conversation_data(file_num)
        
        if not conversations:
            continue
            
        # 准备要发送的数据
        conversation_data = {
            "data": []
        }
        
        # 转换格式并添加user_id
        for conv in conversations:
            conversation_data["data"].append({
                "user_id": TEST_USER_ID,
                "user_input": conv.get("user_input", ""),
                "response": conv.get("response", ""),
                "timestamp": conv.get("time-stamp", datetime.now(timezone.utc).isoformat())
            })
        
        print(f"📊 Sending {len(conversation_data['data'])} conversations...")
        
        try:
            response = requests.post(
                f"{BROKER_URL}/conversation/route",
                json=conversation_data,
                timeout=30
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ SUCCESS!")
                print(f"📋 User: {result.get('user_id')}")
                print(f"🏠 Container: {result.get('container_id')}")
                print(f"🌐 Container URL: {result.get('container_url')}")
                print(f"🆕 New assignment: {result.get('is_new_assignment')}")
                print(f"📊 Proxy success: {result.get('proxy_result', {}).get('success', 'Unknown')}")
            else:
                print(f"❌ FAILED!")
                print(f"Response: {response.text}")
                try:
                    error_detail = response.json()
                    print(f"Error details: {json.dumps(error_detail, indent=2)}")
                except:
                    pass
                    
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_with_requests() 