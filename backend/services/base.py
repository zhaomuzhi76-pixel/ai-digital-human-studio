class Plugin:

    # 默认插件名
    name = "base_plugin"


    def __init__(self):
        pass


    # 子类必须实现
    def run(self, task, context=None):
        raise NotImplementedError(
            "Plugin must implement run()"
        )
