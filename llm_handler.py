import re
import logging
from ollama import AsyncClient
import config


class AchillesBrain:
    def __init__(self):
        self.client = AsyncClient(host=config.OLLAMA_HOST)

    def _clean_speech(self, text):
        if not text:
            return ""

        text = str(text)
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<\|.*?\|>", "", text)
        text = re.sub(r"[\u4e00-\u9fff]+", "", text)
        text = re.sub(r'(?im)^\s*(User|Assistant|System|Ахиллес)\s*:\s*', "", text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def _normalize_history(self, history, memories="", current_speaker=None):
        messages = [
            {"role": "system", "content": config.SYSTEM_PROMPT.strip()}
        ]

        if memories:
            messages.append({
                "role": "system",
                "content": f"Память о пользователе: {memories}"
            })

        clean_history = []
        for item in history:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = item.get("content", "")

            if role not in {"system", "user", "assistant"}:
                continue

            if content is None:
                continue

            content = str(content).strip()
            if not content:
                continue

            clean_history.append({"role": role, "content": content})

        clean_history = clean_history[-6:]

        if current_speaker and clean_history and clean_history[-1]["role"] == "user":
            clean_history[-1]["content"] = (
                f"Имя собеседника: {current_speaker}\n"
                f"Сообщение: {clean_history[-1]['content']}"
            )

        messages.extend(clean_history)
        return messages

    def _extract_content(self, response):
        try:
            return response["message"]["content"] or ""
        except Exception:
            pass

        try:
            return response.message.content or ""
        except Exception:
            pass

        return ""

    async def get_text_response(self, history, memories=""):
        messages = self._normalize_history(history, memories)

        try:
            response = await self.client.chat(
                model=config.TEXT_MODEL,
                messages=messages,
                stream=False,
                think=False,
                options={
                    "temperature": 0.7,        
                    "num_ctx": 3072,           
                    "num_predict": 512,       
                    "repeat_penalty": 1.1,     
                    "top_p": 0.8,
                    }
            )

            raw_content = self._extract_content(response)
            print(f"--- RAW OLLAMA CONTENT: {raw_content!r} ---")

            clean_content = self._clean_speech(raw_content)

            if not clean_content or len(clean_content) < 2:
                logging.warning("⚠️ Модель выдала пустоту или мусор.")
                return "Соберись и спроси еще раз."

            return clean_content

        except Exception as e:
            logging.exception(f"❌ Ошибка в мозгах Ахиллеса: {e}")
            return "Сейчас мой разум в ярости. Технический сбой."

    async def analyze_image(self, image_path):
        try:
            with open(image_path, "rb") as f:
                img = f.read()

            prompt = (
                "Describe this image in one short sentence in Russian. "
                "Answer directly. "
                "Do not output thinking. "
                "Do not output tags or system text."
            )

            res = await self.client.generate(
                model=config.VISION_MODEL,
                prompt=prompt,
                images=[img],
                think=False,
                options={
                    "num_ctx": 2048,
                    "temperature": 0.2,
                    "num_predict": 60
                }
            )

            raw = ""
            try:
                raw = res["response"] or ""
            except Exception:
                raw = getattr(res, "response", "") or ""

            clean = self._clean_speech(raw)
            return clean or "Я не смог описать этот образ."

        except Exception as e:
            logging.exception(f"❌ Ошибка зрения: {e}")
            return "Я не могу разобрать этот образ!"