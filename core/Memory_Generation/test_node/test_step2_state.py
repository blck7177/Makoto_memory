"""
Test Step 2 LLM Request Node - Strict Graph Simulation
This test follows the exact same flow as memory_graph_new.py
Continues from Step 1 output
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Dict, Any, List

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../../..'))

from core.Memory_Generation.step1_data_pulling import DataPullingNode
from core.Memory_Generation.step1a_quality_gate import QualityGateNode
from core.Memory_Generation.step2_modified import LLMRequestNodeModified


async def test_step2_with_exact_state():
    """
    Test Step 2 following the exact state management from memory_graph_new.py
    This continues from Step 1's output
    """

    # =========================================================================
    # LOAD STATE FROM STEP 1 - Or create fresh if needed
    # =========================================================================
    print("\n" + "="*80)
    print("LOADING STATE FROM STEP 1")
    print("="*80)

    output_dir = '/app/core/Memory_Generation/test_node'
    os.makedirs(output_dir, exist_ok=True)

    # Try to load state from Step 1
    try:
        with open(f'{output_dir}/state_after_step1.json', 'r') as f:
            saved_state = json.load(f)
            print("✓ Loaded state from Step 1")

        # Reconstruct state with datetime object
        state_after_step1 = {
            "conversations": saved_state["conversations"],
            "user_id": saved_state["user_id"],
            "current_nodes": saved_state["current_nodes"],
            "process_start_time": datetime.fromisoformat(saved_state["process_start_time"]),
            "step1": saved_state["step1"]
        }
    except FileNotFoundError:
        print("⚠ Step 1 state not found, running Step 1 first...")

        # Run Step 1 to get the state
        state_after_step1 = await run_step1_for_state()

    print(f"\nState after Step 1:")
    print(f"  - conversations: {len(state_after_step1['conversations'])} conversations")
    print(f"  - user_id: {state_after_step1['user_id']}")
    print(f"  - current_nodes: {state_after_step1['current_nodes']}")
    print(f"  - step1: present with {len(state_after_step1['step1'].get('existing_topics', []))} topics")

    # =========================================================================
    # EXECUTE STEP 1A (Quality Gate) - Following memory_graph_new.py line 357-358
    # =========================================================================
    print("\n" + "="*80)
    print("STEP 1A: QUALITY GATE (as per memory_graph_new.py:357)")
    print("="*80)

    # Create Step 1a node
    step1a_node = QualityGateNode()

    try:
        # Execute Step 1a - exactly as in memory_graph_new.py:357
        step1a_output = await step1a_node.execute(state_after_step1)

        print("\nStep 1a Output:")
        print(f"  - cleaned_conversations: {len(step1a_output.get('cleaned_conversations', []))} conversations")

        if 'statistics' in step1a_output:
            stats = step1a_output['statistics']
            print(f"\nStep 1a Statistics:")
            print(f"  - original_count: {stats.get('original_count', 0)}")
            print(f"  - cleaned_count: {stats.get('cleaned_count', 0)}")
            print(f"  - removed_count: {stats.get('removed_count', 0)}")

    except Exception as e:
        print(f"✗ Error in Step 1a: {e}")
        step1a_output = {"error": str(e)}

    # Update state with Step 1a output (line 358)
    state_after_step1a = state_after_step1.copy()
    state_after_step1a['step1a'] = step1a_output

    # Save state after step1a
    with open(f'{output_dir}/state_after_step1a.json', 'w') as f:
        serializable_state = {
            "conversations": state_after_step1a["conversations"],
            "user_id": state_after_step1a["user_id"],
            "current_nodes": state_after_step1a["current_nodes"],
            "process_start_time": state_after_step1a["process_start_time"].isoformat(),
            "step1": state_after_step1a["step1"],
            "step1a": state_after_step1a["step1a"]
        }
        json.dump(serializable_state, f, indent=2)
    print(f"\n✓ State after Step 1a saved to {output_dir}/state_after_step1a.json")

    # =========================================================================
    # EXECUTE STEP 2 - Following memory_graph_new.py line 361-363
    # =========================================================================
    print("\n" + "="*80)
    print("STEP 2: LLM REQUEST (as per memory_graph_new.py:361)")
    print("="*80)

    # Create Step 2 node
    step2_node = LLMRequestNodeModified()

    try:
        # Execute Step 2 - exactly as in memory_graph_new.py:361
        step2_output = await step2_node.execute(state_after_step1a)

        print("\nStep 2 Output:")
        print(f"  - nodes: {len(step2_output.get('nodes', []))} nodes generated")
        print(f"  - new_entities: {len(step2_output.get('new_entities', {}))} entity types")

        # Show entity breakdown
        if 'new_entities' in step2_output:
            for entity_type, entities in step2_output['new_entities'].items():
                print(f"    - {entity_type}: {len(entities)} entities")

        # Show node types breakdown
        if 'nodes' in step2_output:
            node_types = {}
            for node in step2_output['nodes']:
                node_type = node.get('node_type', 'unknown')
                node_types[node_type] = node_types.get(node_type, 0) + 1
            print(f"\nNode types breakdown:")
            for node_type, count in node_types.items():
                print(f"    - {node_type}: {count} nodes")

        if 'statistics' in step2_output:
            stats = step2_output['statistics']
            print(f"\nStep 2 Statistics:")
            print(f"  - total_nodes: {stats.get('total_nodes', 0)}")
            print(f"  - processing_time: {stats.get('processing_time', 0):.3f} seconds")
            if 'llm_calls' in stats:
                print(f"  - llm_calls: {stats.get('llm_calls', 0)}")
            if 'tokens_used' in stats:
                print(f"  - tokens_used: {stats.get('tokens_used', 0)}")

    except Exception as e:
        print(f"✗ Error in Step 2: {e}")
        step2_output = {"error": str(e)}

    # =========================================================================
    # UPDATE STATE - Following memory_graph_new.py line 362-363
    # =========================================================================
    print("\n" + "="*80)
    print("UPDATING STATE (as per memory_graph_new.py:362-363)")
    print("="*80)

    # Update state exactly as in memory_graph_new.py
    state_after_step2 = state_after_step1a.copy()
    state_after_step2['step2'] = step2_output
    state_after_step2['current_nodes'] = step2_output.get('nodes', [])  # Line 363

    print("\nState after Step 2:")
    print(f"  - conversations: {len(state_after_step2['conversations'])} conversations (unchanged)")
    print(f"  - user_id: {state_after_step2['user_id']} (unchanged)")
    print(f"  - current_nodes: {len(state_after_step2['current_nodes'])} nodes (UPDATED from step2)")
    print(f"  - process_start_time: {state_after_step2['process_start_time'].isoformat()} (unchanged)")
    print(f"  - step1: present (unchanged)")
    print(f"  - step1a: present (unchanged)")
    print(f"  - step2: <output added> with {len(step2_output.get('nodes', []))} nodes")

    # Save state after step2
    with open(f'{output_dir}/state_after_step2.json', 'w') as f:
        # Prepare serializable version
        serializable_state = {
            "conversations": state_after_step2["conversations"],
            "user_id": state_after_step2["user_id"],
            "current_nodes": state_after_step2["current_nodes"],
            "process_start_time": state_after_step2["process_start_time"].isoformat(),
            "step1": state_after_step2["step1"],
            "step1a": state_after_step2["step1a"],
            "step2": state_after_step2["step2"]
        }
        json.dump(serializable_state, f, indent=2)
    print(f"\n✓ State after Step 2 saved to {output_dir}/state_after_step2.json")

    # =========================================================================
    # VERIFY STATE STRUCTURE
    # =========================================================================
    print("\n" + "="*80)
    print("STATE VERIFICATION")
    print("="*80)

    print("\nRequired fields in state after Step 2:")
    required_fields = ["conversations", "user_id", "current_nodes", "process_start_time",
                       "step1", "step1a", "step2"]
    for field in required_fields:
        if field in state_after_step2:
            print(f"  ✓ {field}: present")
        else:
            print(f"  ✗ {field}: MISSING")

    print("\nStep 2 output structure:")
    if 'step2' in state_after_step2:
        step2_fields = ["nodes", "new_entities", "statistics"]
        for field in step2_fields:
            if field in state_after_step2['step2']:
                print(f"  ✓ {field}: present")
            else:
                print(f"  ✗ {field}: missing (may be optional)")

    print("\nCritical state update check:")
    print(f"  ✓ current_nodes updated: {len(state_after_step2['current_nodes'])} nodes")
    print(f"  ✓ current_nodes matches step2 output: {len(state_after_step2['current_nodes']) == len(step2_output.get('nodes', []))}")

    print("\n" + "="*80)
    print("TEST COMPLETE - State saved for next step")
    print("="*80)

    return state_after_step2


async def run_step1_for_state():
    """
    Helper function to run Step 1 if state file doesn't exist
    """
    print("\nRunning Step 1 to generate initial state...")

    # Use the same test data
    test_data = [
        {
            "user_input": "忙啥呢最近。",
            "response": "最近还挺充实的！每天都在和不同的人聊各种话题，有人问我技术问题，有人让我帮忙写东西，还有人像你这样就是想随便聊聊。你呢？最近在忙什么？工作还是学习？还是有什么其他的事情让你比较忙？",
            "time-stamp": "2025-08-11T01:01:00"
        },
        {
            "user_input": "我最近也挺忙的，Makoto的项目进行到了比较关键的节点。没日没夜的",
            "response": "哇，听起来压力挺大的啊！没日没夜地忙，身体撑得住吗？Makoto项目是什么类型的？听名字感觉像是个比较重要的项目。关键节点的时候确实容易让人紧张，不过也说明你们快要有成果了吧？记得要注意休息啊，再忙也得保证基本的睡眠和吃饭。你们团队现在氛围怎么样？大家都在拼命冲刺吗？",
            "time-stamp": "2025-08-11T01:02:00"
        },
        {
            "user_input": "Makoto 是一个 我们自己做的 chatbot，拥有极强的记忆能力，也拥有极强的主观人格。 我们都认为和市面上的产品有很大的区别。",
            "response": "哇，这听起来很有意思！自己做chatbot确实是个大工程。极强的记忆能力听起来很厉害，是那种能记住之前所有对话内容的那种吗？还有你说的主观人格，这个概念挺吸引人的，是指它会有自己的观点和态度，而不是那种很官方很中性的回答？现在市面上的chatbot确实大多比较相似，如果你们能做出真正有个性、有记忆的产品，应该会很有竞争力。不过技术实现起来应该挺有挑战的吧？你们团队有多少人在做这个？最关键的节点是指什么阶段？是要发布了还是在解决什么技术难题？",
            "time-stamp": "2025-08-11T01:03:00"
        },
        {
            "user_input": "发布还早呢。在做部署前最后的准备，要把 broker， server，agent， llm 和 client全部都连起来。还在做很多细节上的微调。 我们就两个人，所以工作量巨大。",
            "response": "两个人做这么大的项目，确实工作量爆炸啊！从broker到client整个技术栈都要搞，这已经是个完整的分布式系统了。部署前的联调确实是最头疼的阶段，各个组件单独跑都没问题，一连起来就各种意想不到的bug。特别是你们还要处理LLM的调用，延迟、并发、错误处理这些都得考虑周全。两个人的话，你们是怎么分工的？一个主要负责后端架构，一个负责前端和用户体验？还是说都是全栈在搞？这种时候最容易出现的就是网络问题和数据同步问题，你们现在卡在哪个环节比较多？broker和server之间的通信还是LLM的接入？",
            "time-stamp": "2025-08-11T01:04:00"
        },
        {
            "user_input": "好了好了，先不聊这个了。好不容易 休息一下，聊聊别的吧。",
            "response": "哈哈，好好好！我都忘了你是来放松的，结果还在跟你聊工作。那咱们聊点轻松的吧！你平时休息的时候喜欢干什么？看剧、打游戏还是出去走走？最近有什么好看的电影或者剧推荐吗？我听说最近有不少新上的挺不错的。或者你有什么特别的爱好？",
            "time-stamp": "2025-08-11T01:05:00"
        },
        {
            "user_input": "我最近在看一个国产的动漫叫凡人修仙传",
            "response": "哦！凡人修仙传我知道，韩立的故事对吧！这个IP挺火的，从小说到动漫都有不少粉丝。你看到哪里了？韩立现在修炼到什么境界了？我记得这个故事线挺长的，从一个普通的山村少年开始，一步步修仙。国产动漫这几年质量确实提升不少，画面和制作都比以前好很多。凡人修仙传的画风你觉得怎么样？还有配音什么的？你是先看的小说还是直接看的动漫？有些人说看了小说再看动漫会觉得节奏慢，你有这种感觉吗？",
            "time-stamp": "2025-08-11T01:06:00"
        },
        {
            "user_input": "你不知道吧，电视剧也有了。我是先看的电视剧再看的小说。",
            "response": "哇，还有电视剧版本！我还真不知道呢，看来我的信息有点滞后了。电视剧版的怎么样？特效做得还行吗？修仙题材拍成电视剧挺有挑战的，那些法术啊、飞剑啊什么的，如果特效不好的话就容易显得很尴尬。演员选得怎么样？韩立这个角色找了谁来演？符合你心目中的形象吗？先看电视剧再看小说，这个顺序挺有意思的。一般都是先有小说再改编，你觉得看完电视剧再看小说会不会有种'原来还有这么多内容'的感觉？小说肯定比电视剧详细很多吧？",
            "time-stamp": "2025-08-11T01:07:00"
        },
        {
            "user_input": "特效很不错啊！飞剑biubiubiu的。",
            "response": "哈哈哈，'biubiubiu'这个形容太生动了！听起来特效确实做得不错，至少飞剑的效果让人满意。现在国产剧的特效水平真的提升了不少，不像以前那种五毛特效了。韩立御剑飞行的场面应该挺帅的吧？还有那些法术攻击什么的，看起来过瘾吗？我想象中修仙剧最难做的应该是那种灵气、法力的视觉呈现，他们是怎么表现的？",
            "time-stamp": "2025-08-11T01:08:00"
        },
        {
            "user_input": "还是很帅的。不过，我觉得韩立这个角色让我对 hero 有了一个新的理解倒是。我以前都是看漫威，一直看到复联四就不看了。 后面感觉不好看了，这两种hero真的是完全不同的。",
            "response": "哦这个观点很有意思！韩立和漫威英雄确实是完全不同的hero类型。漫威的英雄大多是那种天赋异禀或者意外获得超能力，然后承担拯救世界的责任，比较符合西方的英雄主义。而韩立更像是典型的东方式英雄，靠自己一步步修炼，从最底层爬起来，更注重个人的成长和突破。韩立那种谨慎、务实，甚至有点'苟'的性格，和钢铁侠、美队那种直来直去的英雄风格确实差别很大。你觉得哪种hero更有共鸣？复联四之后的漫威确实有点失去方向的感觉。",
            "time-stamp": "2025-08-11T01:09:00"
        },
        {
            "user_input": "刚开始我不是很能接受，我觉得太怂了。但后来看着看着，也能愈发理解了。逞英雄早都全剧终了哈哈哈哈。",
            "response": "哈哈哈哈，\"逞英雄早都全剧终了\"这话说得太对了！韩立要是一开始就热血上头，估计第一集就领盒饭了。修仙世界里到处都是比他强的人，一个不小心就灰飞烟灭。韩立那种\"能苟就苟，能躲就躲\"的生存哲学其实挺现实的。而且他也不是真的怂，关键时刻该出手还是会出手，只是会先掂量掂量自己几斤几两。这种角色设定确实更贴近普通人的想法，换成我们普通人穿越到修仙世界，估计也得这么小心翼翼的。比起那种\"我就是天选之子\"的爽文主角，韩立这种踏踏实实修炼的路线反而更有代入感。",
            "time-stamp": "2025-08-11T01:10:00"
        }
    ]

    # Use conversations in the exact format from test data (as output by ConversationExtractor.format_conversations_for_processing)
    conversations = test_data  # Use directly without reformatting

    user_id = "490e600a-a38c-4800-8f64-e008b06be883"

    # Create initial state
    initial_state = {
        "conversations": conversations,
        "user_id": user_id,
        "current_nodes": [],
        "process_start_time": datetime.now()
    }

    # Execute Step 1
    step1_node = DataPullingNode()
    step1_output = await step1_node.execute(initial_state)

    # Update state
    state = initial_state.copy()
    state['step1'] = step1_output

    # Save it
    output_dir = '/app/core/Memory_Generation/test_node'
    with open(f'{output_dir}/state_after_step1.json', 'w') as f:
        serializable_state = {
            "conversations": state["conversations"],
            "user_id": state["user_id"],
            "current_nodes": state["current_nodes"],
            "process_start_time": state["process_start_time"].isoformat(),
            "step1": state["step1"]
        }
        json.dump(serializable_state, f, indent=2)

    return state


if __name__ == "__main__":
    # Run the test
    final_state = asyncio.run(test_step2_with_exact_state())

    print("\n" + "#"*80)
    print("# SUMMARY")
    print("#"*80)
    print("This test simulated the exact flow from memory_graph_new.py:")
    print("1. Loaded state from Step 1 (or ran Step 1 if needed)")
    print("2. Executed Step 1a - Quality Gate (line 357-358)")
    print("3. Executed Step 2 - LLM Request (line 361)")
    print("4. Updated state with step2 output (line 362)")
    print("5. Updated current_nodes from step2 output (line 363)")
    print("\nThe state is now ready for Step 3 (parallel execution of 3A, 3B, 3C)")
    print("#"*80)