import os
import torch
import whisper
import subprocess  # Используем вместо pydub
import config

class AchillesVoice:
    def __init__(self):
        print("[*] Загрузка Whisper (CPU)...")
        self.stt_model = whisper.load_model("base", device="cpu")
        
        print("[*] Загрузка Silero TTS (CPU)...")
        self.device = torch.device('cpu')
        self.tts_model, _ = torch.hub.load(repo_or_dir='snakers4/silero-models',
                                          model='silero_tts',
                                          language='ru',
                                          speaker='v4_ru')
        self.tts_model.to(self.device)

    def ogg_to_wav(self, ogg_path):
        """Конвертация через прямой вызов ffmpeg (без pydub)."""
        wav_path = ogg_path.replace(".ogg", ".wav")
        # Вызываем ffmpeg напрямую через консоль
        command = ['ffmpeg', '-y', '-i', ogg_path, wav_path]
        subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return wav_path

    async def listen(self, ogg_path):
        """Превращаем голос в текст."""
        wav_path = self.ogg_to_wav(ogg_path)
        result = self.stt_model.transcribe(wav_path, language="ru")
        if os.path.exists(wav_path): os.remove(wav_path)
        return result["text"]

    def speak(self, text, output_path):
        """Превращаем текст в голос."""
        clean_text = text.replace("*", "").replace("#", "")
        self.tts_model.save_wav(text=clean_text,
                                speaker='aidar',
                                sample_rate=48000,
                                audio_path=output_path)
        return output_path