from llm.provider import ModelProvider

model = ModelProvider()

reply = model.ask("tell me your model name in one sentence")

print(reply)