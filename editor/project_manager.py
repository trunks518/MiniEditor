import os
import json
from pathlib import Path

from editor.logger import Logger

class ProjectManager:
    current_project_path = None
    project_data = {}

    @classmethod
    def open_project(cls, directory: str):
        directory = Path(directory)

        if not directory.exists():
            raise FileNotFoundError("Project folder does not exist")

        # Ensure assets + scenes folders
        assets = directory / "images"
        scenes = directory / "scenes"
        prefabs = directory / "prefabs"

        assets.mkdir(exist_ok=True)
        scenes.mkdir(exist_ok=True)
        prefabs.mkdir(exist_ok=True)

        cls.current_project_path = directory

        # Load or create project.json
        config = directory / "project.json"
        if config.exists():
            with open(config, "r", encoding="utf-8") as f:
                cls.project_data = json.load(f)
        else:
            cls.project_data = {
                "name": directory.name,
                "engine_version": "v2.1.0",
                "editor_version": "0.1.0",
                "scenes":[],
                "setting":{"input":[]}
            }
            cls.save_project()

        existing_order = cls.project_data.get("scenes", [])
        new_order = []

        # Keep listed scenes that still exist
        for s in existing_order:
            if (scenes / s).exists():
                new_order.append(s)

        # Add new scenes not previously listed
        for f in scenes.glob("*.scene"):
            if f.name not in new_order:
                new_order.append(f.name)

        # Save merged ordering
        cls.project_data["scenes"] = new_order
        cls.save_project()

        return cls.project_data

    @classmethod
    def save_project(cls):
        if cls.current_project_path is None:
            return

        config = cls.current_project_path / "project.json"
        with open(config, "w", encoding="utf-8") as f:
            json.dump(cls.project_data, f, indent=2)

    @classmethod
    def get_assets_path(cls):
        return cls.current_project_path if cls.current_project_path else None

    @classmethod
    def get_scenes_path(cls):
        return cls.current_project_path if cls.current_project_path else None
    
    @staticmethod
    def get_input_bindings():
        data = ProjectManager.project_data
        return data.get("settings", {}).get("input", [])
    
    @staticmethod
    def set_input_bindings(bindings):
        data = ProjectManager.project_data
        settings = data.setdefault("settings", {})
        settings["input"] = bindings
        ProjectManager.save_project()
