import os
import importlib
import traceback
# 直接导入并注册插件
from backend.registry.plugins.image.plugin import Plugin as ImagePlugin
from backend.registry.plugins.llm.plugin import Plugin as LLMPlugin
from backend.registry.plugins.sadtalker.plugin import Plugin as SadTalkerPlugin

PLUGIN_MAP = {}

# =========================
# Alias Mapping（新增兼容层）
# =========================
PLUGIN_ALIAS = {
    "image_enhance": "image",    
    "image_edit": "image",
    "video_sadtalker": "sadtalker",
    "llm_chat": "llm",  # 确保这个任务类型对应的插件已加载

    # 原名直通
    "image": "image",
    "sadtalker": "sadtalker",
    "llm": "llm",
}

# =========================
# 注册插件
# =========================
def register(name, cls):
    if not name or not cls:
        print(f"[ERROR] Plugin registration failed: missing name or class.")
        return

    if name in PLUGIN_MAP:
        print(f"[WARN] duplicate plugin: {name}")
        return

    PLUGIN_MAP[name] = cls
    print(f"[OK] Registered plugin: {name} -> {cls.__name__}")

# =========================
# 获取插件（仅增强，不改原逻辑）
# =========================
def get_plugin(name):
    if not name:
        return None

    name = str(name)

    # 原始命中
    plugin = PLUGIN_MAP.get(name)
    if plugin:
        return plugin

    # alias fallback
    alias_name = PLUGIN_ALIAS.get(name)

    if alias_name:
        plugin = PLUGIN_MAP.get(alias_name)
        if plugin:
            print(f"[PluginAlias] {name} -> {alias_name}")
            return plugin

    # 插件未找到
    print(f"[ERROR] Plugin not found for task type: {name}")
    return None

# =========================
# 自动扫描插件目录
# =========================
def load_plugins():
    PLUGIN_MAP.clear()

    base_path = os.path.abspath(
        os.path.join(
            os.path.dirname(__file__),
            "plugins"
        )
    )

    if not os.path.exists(base_path):
        print(f"[PluginRegistry] no plugins dir: {base_path}")
        return

    print("[INFO] Scanning plugin directory...")

    for plugin_name in os.listdir(base_path):
        plugin_path = os.path.join(base_path, plugin_name)

        if not os.path.isdir(plugin_path):
            continue

        try:
            module_path = f"backend.registry.plugins.{plugin_name}.plugin"
            module = importlib.import_module(module_path)

            if hasattr(module, "Plugin"):
                register(plugin_name, module.Plugin)
            else:
                print(f"[SKIP] {plugin_name}: no Plugin class")

        except Exception as e:
            print(f"[PLUGIN LOAD ERROR] {plugin_name}: {e}")
            traceback.print_exc()

    # =========================
    # DEBUG
    # =========================
    print("\n==== Plugin Registry ====")

    for k, v in PLUGIN_MAP.items():
        print(f"{k} -> {v.__name__}")

    print("========================\n")

