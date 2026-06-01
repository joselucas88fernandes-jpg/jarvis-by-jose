import os
import sys
import json
import time
import threading
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from google.genai import types
from core.tool_registry import ToolRegistry

def get_base_dir() -> Path:
    return Path(__file__).resolve().parent.parent

BASE_DIR = get_base_dir()
LOGS_DIR = BASE_DIR / "logs"
AUDIT_LOG = LOGS_DIR / "autogpt_audit.log"

def write_audit_log(message: str):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")

class AutoGPTRunner:
    def __init__(self, client: Any, registry: ToolRegistry, speak_cb: Callable[[str], None]):
        self.client = client
        self.registry = registry
        self.speak_cb = speak_cb
        
        self.is_running = False
        self.max_cycles = 10
        self.run_until_complete = False
        self.hard_limit = 50
        
        self.current_goal = ""
        self._loop_thread = None
        
        # Loop detection
        self.last_actions = [] 
        self.last_errors = []

    def start(self, goal: str, cycles: int, until_complete: bool):
        if self.is_running:
            return
        
        self.current_goal = goal
        self.max_cycles = cycles
        self.run_until_complete = until_complete
        self.is_running = True
        self.last_actions = []
        self.last_errors = []
        
        self.speak_cb(f"Iniciando tarefa autônoma: {goal[:50]}, senhor.")
        write_audit_log(f"\n--- START AUTONOMOUS TASK: {goal} ---")
        
        self._loop_thread = threading.Thread(target=self._run_loop, daemon=True)
        self._loop_thread.start()

    def stop(self):
        self.is_running = False
        write_audit_log("!!! AUTO-GPT STOPPED BY USER !!!")

    def _run_loop(self):
        cycle = 0
        context_history = [] 
        
        while self.is_running:
            cycle += 1
            
            # 1. Safety Guardrails
            if cycle > self.hard_limit:
                self._abort_with_msg(f"Hard limit of {self.hard_limit} cycles reached.")
                break
            
            if not self.run_until_complete and cycle > self.max_cycles:
                self._abort_with_msg(f"Manual limit of {self.max_cycles} cycles reached.")
                break

            # 2. Reasoning Phase
            try:
                write_audit_log(f"--- Cycle {cycle} ---")
                thought_data = self._get_next_action(context_history)
                
                thought = thought_data.get("thought", "Thinking...")
                reasoning = thought_data.get("reasoning", "")
                tool_call = thought_data.get("tool_call")
                is_done = thought_data.get("is_complete", False)

                write_audit_log(f"THOUGHT: {thought}")
                if reasoning: write_audit_log(f"REASONING: {reasoning}")

                if is_done:
                    final_msg = thought or "Task completed successfully, sir."
                    self.speak_cb(final_msg)
                    write_audit_log(f"SUCCESS: {final_msg}")
                    self.is_running = False
                    break

                if not tool_call:
                    self._abort_with_msg("Gemini failed to provide a tool call.")
                    break

                # 3. Action Phase
                tool_name = tool_call.get("name")
                tool_args = tool_call.get("arguments", {})
                
                # Loop Detection (Identical calls)
                action_sig = f"{tool_name}:{json.dumps(tool_args, sort_keys=True)}"
                self.last_actions.append(action_sig)
                if len(self.last_actions) > 3: self.last_actions.pop(0)
                
                if len(self.last_actions) == 3 and all(a == self.last_actions[0] for a in self.last_actions):
                    self._abort_with_msg("Loop detected: Identical tool calls 3 times consecutively.")
                    break

                write_audit_log(f"ACTION: {tool_name}({tool_args})")
                
                # Execution
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                observation = loop.run_until_complete(self.registry.execute(tool_name, tool_args))
                
                write_audit_log(f"OBSERVATION: {observation}")
                
                # Add to internal context
                context_history.append({
                    "role": "model",
                    "content": f"Thought: {thought}\nAction: {tool_name}\nArguments: {tool_args}"
                })
                context_history.append({
                    "role": "user",
                    "content": f"Observation: {observation}"
                })

            except Exception as e:
                err_str = str(e)
                write_audit_log(f"ERROR: {err_str}")
                
                self.last_errors.append(err_str)
                if len(self.last_errors) > 3: self.last_errors.pop(0)
                if len(self.last_errors) == 3 and all(er == self.last_errors[0] for er in self.last_errors):
                     self._abort_with_msg("Loop detected: Repeated execution errors.")
                     break
                
                time.sleep(2) 

            time.sleep(1.5)

    def _abort_with_msg(self, msg: str):
        write_audit_log(f"ABORT: {msg}")
        self.speak_cb(f"Interrompendo loop autônomo. {msg}")
        self.is_running = False

    def _get_next_action(self, history: List[Dict]) -> dict:
        """Structured reasoning via Gemini."""
        tools_desc = self.registry.get_tool_declarations()
        
        system_instr = (
            f"You are the autonomous core of JARVIS.\n"
            f"GOAL: {self.current_goal}\n\n"
            f"AVAILABLE TOOLS:\n{json.dumps(tools_desc, indent=2)}\n\n"
            f"OPERATING INSTRUCTIONS:\n"
            f"1. Use tools to progress toward the goal.\n"
            f"2. If you are stuck or finished, set 'is_complete' to true.\n"
            f"3. Return ONLY a JSON matching this schema:\n"
            f"{{\"thought\": \"concise plan step\", \"reasoning\": \"why this tool\", \"tool_call\": {{\"name\": \"tool_name\", \"arguments\": {{}}}}, \"is_complete\": false}}\n"
        )
        
        # Build contents from history
        contents = [types.Content(role="user", parts=[types.Part.from_text(text=system_instr)])]
        for h in history[-10:]: # Rolling window of 10 turns
            role = "user" if h["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=h["content"])]))
            
        # Trigger next thought
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text="Next step?")]))

        try:
            res = self.client.models.generate_content(
                model="gemini-2.0-flash-lite",
                contents=contents,
                config={'response_mime_type': 'application/json'}
            )
            return json.loads(res.text)
        except Exception as e:
            write_audit_log(f"LLM Reasoning Error: {e}")
            return {"thought": "I am having trouble reasoning.", "is_complete": False}
