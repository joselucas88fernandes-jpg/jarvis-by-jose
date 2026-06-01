import asyncio
import threading
import traceback
import os
import json
import importlib.util
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from memory.local_vectordb import add_memory_async

BASE_DIR = Path(__file__).resolve().parent.parent
ACTIONS_DIR = BASE_DIR / "actions"
CONFIG_FILE = BASE_DIR / "core" / "plugins_config.json"
PROJECTS_DIR = BASE_DIR / "projects"

def _is_path_safe(path_str: str) -> bool:
    try:
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        if not path_str or path_str in [".", "projects", "./projects"]:
            return True
        
        # If it's already an absolute path starting with PROJECTS_DIR, it might be safe
        p = Path(path_str)
        if p.is_absolute():
            return PROJECTS_DIR.resolve() in p.resolve().parents or p.resolve() == PROJECTS_DIR.resolve()
            
        full_path = (PROJECTS_DIR / path_str).resolve()
        return PROJECTS_DIR.resolve() in full_path.parents or full_path == PROJECTS_DIR.resolve()
    except:
        return False

class ToolRegistry:
    def __init__(self, ui: Any, client: Any, speak_cb: Callable[[str], None]):
        self.ui = ui
        self.client = client
        self.speak_cb = speak_cb
        self.plugins: Dict[str, Any] = {} # Loaded modules
        self.config: Dict[str, Any] = {}  # Enabled state
        
        self._load_config()
        self.discover_plugins()

    def _load_config(self):
        if CONFIG_FILE.exists():
            try:
                self.config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except:
                self.config = {}
        else:
            self.config = {}

    def _save_config(self):
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(self.config, indent=4), encoding="utf-8")

    def discover_plugins(self):
        """Dynamically scan actions/ for PLUGIN_MANIFEST."""
        print("[ToolRegistry] 🔎 Scanning for plugins...")
        for file in ACTIONS_DIR.glob("*.py"):
            if file.name == "__init__.py": continue
            
            module_name = file.stem
            try:
                spec = importlib.util.spec_from_file_location(module_name, file)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                if hasattr(module, "PLUGIN_MANIFEST") and hasattr(module, "execute"):
                    manifest = module.PLUGIN_MANIFEST
                    tool_name = manifest["name"]
                    self.plugins[tool_name] = module
                    
                    # Initialize config if new
                    if tool_name not in self.config:
                        self.config[tool_name] = {
                            "enabled": True,
                            "description": manifest.get("description", "")
                        }
                    print(f"[ToolRegistry] ✅ Registered: {tool_name}")
            except Exception as e:
                print(f"[ToolRegistry] ❌ Error loading {module_name}: {e}")
        
        self._save_config()

    def get_tool_declarations(self) -> List[Dict[str, Any]]:
        """Return list of declarations for Gemini, filtering disabled ones."""
        decls = []
        for name, module in self.plugins.items():
            if self.config.get(name, {}).get("enabled", True):
                decls.append(module.PLUGIN_MANIFEST)
        return decls

    def toggle_plugin(self, name: str, enabled: bool):
        if name in self.config:
            self.config[name]["enabled"] = enabled
            self._save_config()
            print(f"[ToolRegistry] 🔌 Plugin '{name}' {'Enabled' if enabled else 'Disabled'}")

    async def execute(self, name: str, args: Dict[str, Any]) -> str:
        """Execute a tool with safety checks and hot-reload awareness."""
        
        # Internal save_memory handling
        if name == "save_memory":
            raw_text = args.get("raw_text", "")
            if raw_text:
                add_memory_async(raw_text, self.client)
            return "Journaling memory in background, sir."

        # Check if enabled
        if not self.config.get(name, {}).get("enabled", True):
            return f"Error: Tool '{name}' is currently disabled in system settings."

        # Fetch module
        module = self.plugins.get(name)
        if not module:
            return f"Error: Tool '{name}' not found."

        # Sandbox Guardrails
        if name in ["file_controller", "code_helper", "dev_agent"]:
            for key in ["path", "file_path", "output_path", "destination"]:
                if key in args:
                    if not _is_path_safe(args[key]):
                        return f"Access Denied: Path '{args[key]}' is restricted to the sandbox."
                    
                    # Ensure path is absolute within projects for the action
                    p = Path(args[key])
                    if not p.is_absolute():
                        args[key] = str((PROJECTS_DIR / args[key]).resolve())

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, 
                lambda: module.execute(
                    parameters=args, 
                    player=self.ui, 
                    speak=self.speak_cb,
                    client=self.client
                )
            )
            return result or "Done."
        except Exception as e:
            traceback.print_exc()
            return f"Plugin Error ({name}): {e}"
