#!/usr/bin/env python3
import json
from typing import List, Dict, Any
from collections import defaultdict

def analyze_monitor_endpoints(file_path: str):
    """分析monitor发起的端点安全性"""
    
    endpoints = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    endpoints.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    
    # 分析结果
    monitor_endpoints = []
    monitor_no_hmac = []
    monitor_with_client = []
    
    for ep in endpoints:
        if "monitor" in ep.get("endpoint_caller", []):
            monitor_endpoints.append(ep)
            
            # 检查是否有HMAC保护
            if ep.get("endpoint_protection") != "HMAC":
                monitor_no_hmac.append(ep)
            
            # 检查是否同时允许client访问
            if "client" in ep.get("endpoint_caller", []):
                monitor_with_client.append(ep)
    
    # 打印报告
    print("=" * 80)
    print("Monitor端点安全分析报告")
    print("=" * 80)
    
    print(f"\n📊 统计信息:")
    print(f"  - 总端点数: {len(endpoints)}")
    print(f"  - Monitor可调用端点数: {len(monitor_endpoints)}")
    print(f"  - 无HMAC保护的Monitor端点: {len(monitor_no_hmac)}")
    print(f"  - 同时允许Client访问的端点: {len(monitor_with_client)}")
    
    if monitor_no_hmac:
        print(f"\n⚠️  警告：以下Monitor端点没有HMAC保护:")
        print("-" * 80)
        for ep in monitor_no_hmac:
            print(f"  路径: {ep['endpoint_path']}")
            print(f"    类型: {ep['endpoint_type']}")
            print(f"    调用者: {ep['endpoint_caller']}")
            print(f"    保护: {ep['endpoint_protection']}")
            print(f"    描述: {ep['description']}")
            print()
    
    # 分析Monitor端点的路径模式
    admin_paths = []
    non_admin_paths = []
    
    for ep in monitor_endpoints:
        if ep['endpoint_path'].startswith('/admin'):
            admin_paths.append(ep)
        else:
            non_admin_paths.append(ep)
    
    print(f"\n📁 路径分析:")
    print(f"  - /admin/* 路径下的Monitor端点: {len(admin_paths)}")
    print(f"  - 非/admin路径的Monitor端点: {len(non_admin_paths)}")
    
    # 检查所有/admin路径是否都有HMAC
    admin_no_hmac = [ep for ep in admin_paths if ep.get("endpoint_protection") != "HMAC"]
    if admin_no_hmac:
        print(f"\n🚨 严重问题：以下/admin路径没有HMAC保护:")
        for ep in admin_no_hmac:
            print(f"  - {ep['endpoint_path']} ({ep['endpoint_type']})")
    else:
        print(f"\n✅ 所有/admin路径都有HMAC保护")
    
    # 非admin路径的详细分析
    if non_admin_paths:
        print(f"\n📋 非/admin路径的Monitor端点:")
        for ep in non_admin_paths:
            status = "✅ HMAC" if ep.get("endpoint_protection") == "HMAC" else "⚠️  无保护"
            shared = " (与client共享)" if "client" in ep.get("endpoint_caller", []) else ""
            print(f"  [{status}] {ep['endpoint_path']}{shared}")
            print(f"       描述: {ep['description']}")
    
    # 按保护类型分组
    protection_groups = defaultdict(list)
    for ep in monitor_endpoints:
        protection_groups[ep.get("endpoint_protection", "None")].append(ep)
    
    print(f"\n🔐 按保护类型分组:")
    for protection, eps in sorted(protection_groups.items()):
        print(f"  - {protection}: {len(eps)} 个端点")
        if protection != "HMAC":
            for ep in eps[:5]:  # 只显示前5个
                print(f"      • {ep['endpoint_path']}")
            if len(eps) > 5:
                print(f"      ... 还有 {len(eps) - 5} 个")
    
    # 建议
    print("\n💡 安全建议:")
    if monitor_no_hmac:
        print("  1. ⚠️  存在未使用HMAC保护的Monitor端点，建议检查:")
        for ep in monitor_no_hmac:
            if ep['endpoint_path'] in ['/', '/health', '/broker/health']:
                print(f"     - {ep['endpoint_path']}: 健康检查端点，可能不需要HMAC")
            else:
                print(f"     - {ep['endpoint_path']}: 建议添加HMAC保护")
    else:
        print("  ✅ 所有Monitor端点都使用了适当的保护机制")
    
    return {
        "total_endpoints": len(endpoints),
        "monitor_endpoints": len(monitor_endpoints),
        "monitor_no_hmac": monitor_no_hmac,
        "monitor_with_client": monitor_with_client,
        "admin_paths": admin_paths,
        "non_admin_paths": non_admin_paths
    }

if __name__ == "__main__":
    file_path = "all_endpoints_detailed.jsonl"
    results = analyze_monitor_endpoints(file_path)