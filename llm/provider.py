from ollama import chat


class ModelProvider:
    def ask(self, prompt: str) -> str:
        response = chat(
            model="qwen3",
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        )

        return response["message"]["content"]