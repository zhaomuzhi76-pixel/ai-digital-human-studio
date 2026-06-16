from backend.registry.plugin_registry import load_plugins, get_plugin

load_plugins()

plugins = [
    "llm_chat",
    "image_enhance",
    "sadtalker",
    "xtts_stream",
    "sadtalker_realtime"
]

test_input = {
    "text": "hello",
    "image": None,
    "audio": None
}

for name in plugins:
    try:
        plugin_cls = get_plugin(name)

        if not plugin_cls:
            print(f"[❌ NOT FOUND] {name}")
            continue

        plugin = plugin_cls()

        print(f"\n[TEST] {name}")

        # 通用调用
        result = plugin.run(test_input)

        print("[OK]", result)

    except Exception as e:
        print(f"[FAIL] {name} -> {str(e)}")
