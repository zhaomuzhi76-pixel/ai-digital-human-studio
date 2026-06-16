# MS Voice module disabled
class MSVoice:
    def gradio_languages(self):
        return ["English"]
    
    def gradio_voices(self):
        # 返回模拟的 voice 对象
        class MockVoice:
            def getDisplayName(self):
                return "Microsoft Voice - English (US)"
        return [MockVoice()]
    
    selected_language = "English"

class MSVoiceManager:
    def __init__(self, lang="English"):
        self.lang = lang
        self.selected_language = lang
    
    def get_all_language_names(self):
        return ["English"]
    
    def get_voices(self, lang="English"):
        class MockVoice:
            def getDisplayName(self):
                return "Microsoft Voice - English (US)"
        return [MockVoice()]
    
    def get_voice(self, voice_name):
        return None

MS_VOICES = []
