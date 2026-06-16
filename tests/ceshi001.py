from backend.llm.llm_router import llm_stream_generate

for i in llm_stream_generate("你好"):
    print(i)
