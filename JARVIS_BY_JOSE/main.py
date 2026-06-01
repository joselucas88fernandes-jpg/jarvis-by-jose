import os
# Desativa logs redundantes de janela do Qt antes de tudo
os.environ["QT_LOGGING_RULES"] = "qt.qpa.window=false"

import sys
from PyQt6.QtWidgets import QApplication

# ============================================================================
# 1. INICIALIZAÇÃO OBRIGATÓRIA DO MOTOR GRÁFICO (STARK INDUSTRIAL STANDARDS)
# ============================================================================
# Criamos a QApplication imediatamente. Nenhum QWidget pode nascer antes disso.
app = QApplication(sys.argv)

# ============================================================================
# 2. IMPORTS COGNITIVOS E DE SUBSISTEMAS (AGORA SEGUROS NA MEMÓRIA)
# ============================================================================
import asyncio
import re
import threading
import json
import traceback
import time
from pathlib import Path

import sounddevice as sd
import numpy as np
from google import genai
from google.genai import types

# Importações de núcleo e memória
from core.audio_handler import AudioHandler
from core.tool_registry import ToolRegistry
from core.chat_manager import ChatManager
from agent.autogpt_runner import AutoGPTRunner
from memory.local_vectordb import query_memories, initialize_db

# Agora que a QApplication está viva, importar a interface é 100% seguro
from ui import JarvisUI

def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
PROMPT_PATH     = BASE_DIR / "core" / "prompt.txt"
MODEL_ID        = "gemini-2.0-flash" 

def _get_api_key() -> str:
    with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["gemini_api_key"]

def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "You are JARVIS, Tony Stark's AI assistant. "
            "Be concise, direct, and always use the provided tools to complete tasks. "
            "Never simulate or guess results — always call the appropriate tool."
        )

class JarvisAssistant:
    def __init__(self, ui: JarvisUI):
        self.ui = ui
        self.client = genai.Client(api_key=_get_api_key(), http_options={"api_version": "v1beta"})
        self.chat_manager = ChatManager()
        self.chat_manager.create_chat(temporary=False) 
        
        self.loop = asyncio.new_event_loop()
        self.audio_handler = AudioHandler(model_size="base", compute_type="int8")
        self.audio_handler.on_recording_start = self._on_recording_start
        self.audio_handler.on_recording_stop = self._on_recording_stop
        self.audio_handler.on_transcription_ready = self._on_transcription_ready
        
        self.registry = ToolRegistry(self.ui, self.client, self.speak)
        self.ui._win.set_tool_registry(self.registry)
        
        # AutoGPT Integration
        self.autogpt = AutoGPTRunner(self.client, self.registry, self.speak)
        self.ui._win.autogpt.start_requested.connect(self._on_autogpt_start)
        self.ui._win.autogpt.stop_requested.connect(self._on_autogpt_stop)
        
        self.ui.on_text_command = self._on_text_command
        self._is_speaking = False
        self._turn_count = 0
        self._last_input = ""

        threading.Thread(target=self._run_event_loop, daemon=True).start()
        threading.Thread(target=self.audio_handler.load_model, daemon=True).start()
        initialize_db()

    def _run_event_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _on_recording_start(self): self.ui.set_state("RECORDING")
    def _on_recording_stop(self): self.ui.set_state("THINKING")

    def _on_transcription_ready(self, text):
        if not text:
            self.ui.set_state("LISTENING")
            return
        self.ui.write_log(f"You: {text}")
        self._last_input = text
        asyncio.run_coroutine_threadsafe(self._process_interaction(text), self.loop)

    def _on_text_command(self, text):
        self.ui.write_log(f"You: {text}")
        self._last_input = text
        asyncio.run_coroutine_threadsafe(self._process_interaction(text), self.loop)

    def _on_autogpt_start(self, goal, cycles, until_complete):
        # Use goal from parameter or fall back to last user input
        target_goal = goal or self._last_input or "Research JARVIS AI."
        self.ui.write_log(f"SYS: Auto-GPT Loop Started. Goal: {target_goal}")
        self.ui._win.autogpt.set_running(True)
        self.autogpt.start(target_goal, cycles, until_complete)
        # We need a way to detect when it's done to reset the UI button
        threading.Thread(target=self._monitor_autogpt, daemon=True).start()

    def _on_autogpt_stop(self):
        self.autogpt.stop()
        self.ui._win.autogpt.set_running(False)
        self.speak("Tarefa autônoma interrompida, senhor.")

    def _monitor_autogpt(self):
        while self.autogpt.is_running:
            time.sleep(1)
        self.ui._win.autogpt.set_running(False)

    def speak(self, text: str):
        self.ui.write_log(f"Jarvis: {text}")
        asyncio.run_coroutine_threadsafe(self._process_interaction(text, silent_input=True), self.loop)

    def _get_config(self, user_input: str) -> types.GenerateContentConfig:
        from datetime import datetime
        memories = query_memories(user_input, top_k=5)
        mem_str = "\n".join([f"- {m['text']} ({m['theme']})" for m in memories])
        sys_prompt = _load_system_prompt()
        now = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")
        
        context = (
            f"[CURRENT DATE & TIME]\n{time_str}\n\n"
            f"[LANGUAGE]\nThe user is speaking in Portuguese. Always respond in Portuguese.\n\n"
            f"[MEMORIES FOUND]\n{mem_str if mem_str else 'No relevant memories found.'}\n\n"
            f"[SANDBOX]\nYou have full control over the './projects' directory.\n\n"
            f"{sys_prompt}"
        )

        active_tools = self.registry.get_tool_declarations()

        return types.GenerateContentConfig(
            system_instruction=context,
            tools=[{"function_declarations": active_tools}],
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Charon")
                )
            ),
        )

    async def _process_interaction(self, text, silent_input=False):
        if not silent_input:
            tl = text.lower()
            if any(cmd in tl for cmd in ["start a new conversation", "iniciar nova conversa"]):
                self.speak("Iniciando nova conversa persistente, senhor.")
                await asyncio.sleep(1.5)
                self.chat_manager.create_chat(temporary=False)
                self.ui.write_log("SYS: New persistent session.")
                self._turn_count = 0
                return
            if any(cmd in tl for cmd in ["open a temporary chat", "conversa temporária"]):
                self.speak("Iniciando sessão temporária. Nada será gravado.")
                await asyncio.sleep(1.5)
                self.chat_manager.create_chat(temporary=True)
                self.ui.write_log("SYS: Temporary session.")
                self._turn_count = 0
                return

            self.ui.set_state("THINKING")
            self.chat_manager.add_message("user", text)
            self._turn_count += 1

        try:
            history_objs = self.chat_manager.get_messages(self.chat_manager.active_chat_id)
            contents = []
            for m in history_objs[-15:]:
                role = "user" if m["role"] == "user" else "model"
                contents.append(types.Content(role=role, parts=[types.Part.from_text(text=m["content"])]))
            
            config = self._get_config(text)
            response = await asyncio.to_thread(self.client.models.generate_content, model=MODEL_ID, contents=contents, config=config)
            
            while response.candidates[0].content.parts and any(p.function_call for p in response.candidates[0].content.parts):
                function_calls = [p.function_call for p in response.candidates[0].content.parts if p.function_call]
                tool_responses = []
                for fc in function_calls:
                    res_text = await self.registry.execute(fc.name, dict(fc.args or {}))
                    tool_responses.append(types.Part.from_function_response(name=fc.name, response={"result": res_text}))
                
                contents.append(response.candidates[0].content)
                contents.append(types.Content(role="tool", parts=tool_responses))
                
                response = await asyncio.to_thread(self.client.models.generate_content, model=MODEL_ID, contents=contents, config=config)

            full_text = ""
            audio_data = None
            for part in response.candidates[0].content.parts:
                if part.text: full_text += part.text
                if part.inline_data: audio_data = part.inline_data.data
            
            if full_text and not silent_input:
                self.ui.write_log(f"Jarvis: {full_text}")
                self.chat_manager.add_message("assistant", full_text)
                if self._turn_count == 2 and not self.chat_manager.is_temporary:
                    threading.Thread(target=self._generate_chat_title, args=(text, full_text), daemon=True).start()
            
            if audio_data: await self._play_audio_async(audio_data)
            else: self.ui.set_state("LISTENING")

        except Exception as e:
            traceback.print_exc()
            self.ui.set_state("LISTENING")

    def _generate_chat_title(self, user_txt, ai_txt):
        try:
            prompt = f"Generate a short (max 4 words) title for a conversation starting with: User: '{user_txt}' Assistant: '{ai_txt}'"
            res = self.client.models.generate_content(model="gemini-2.0-flash-lite", contents=prompt)
            title = res.text.strip().replace('"', '')
            self.chat_manager.rename_chat(self.chat_manager.active_chat_id, title)
        except: pass

    async def _play_audio_async(self, audio_bytes):
        self.ui.set_state("SPEAKING")
        try:
            audio_np = np.frombuffer(audio_bytes, dtype=np.int16)
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, lambda: self._play_audio_blocking(audio_np))
        except Exception as e:
            print(f"[JARVIS] ❌ Playback error: {e}")
        finally:
            if not self.ui.muted: self.ui.set_state("LISTENING")

    def _play_audio_blocking(self, audio_np):
        try:
            sd.play(audio_np, samplerate=24000)
            sd.wait()
        except Exception as e: print(f"[JARVIS] ❌ sd.play error: {e}")

def main():
    ui = JarvisUI("face.png")
    def runner():
        ui.wait_for_api_key()
        assistant = JarvisAssistant(ui)
        assistant.audio_handler.start_ptt_listener()
        print("[JARVIS] ✅ System ready. Hold CTRL+SHIFT to speak.")

    threading.Thread(target=runner, daemon=True).start()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
