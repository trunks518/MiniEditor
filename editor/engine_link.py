from pathlib import Path
from editor.theme_manager import ThemeManager

class EngineLink:
    CONFIG = Path(__file__).parent.parent / "editor_config.json"

    @staticmethod
    def get_engine_path():
        """
        Returns the *parent folder* that contains the MiniEngine/ package.

        Example:
            If MiniEngine is located at:
                C:/Projects/MyGame/MiniEngine/

            Then this function MUST return:
                C:/Projects/MyGame
        """

        cfg = ThemeManager.load_config()
        raw_path = cfg.get("engine_path", "")
        p = Path(raw_path)

        # -----------------------------
        # 1. Raw path is invalid
        # -----------------------------
        if not raw_path or not p.exists():
            raise RuntimeError(
                f"[EngineLink] Invalid engine_path in editor_config.json: '{raw_path}'"
            )

        # -----------------------------
        # 2. User selected the MiniEngine/ folder itself
        # -----------------------------
        if p.name.lower() == "miniengine":
            parent = p.parent
            if (parent / "MiniEngine").exists():
                return str(parent)
            else:
                raise RuntimeError(
                    f"[EngineLink] MiniEngine folder exists but parent is invalid: {parent}"
                )

        # -----------------------------
        # 3. User selected the parent folder already
        # -----------------------------
        if (p / "MiniEngine").exists():
            return str(p)

        # -----------------------------
        # 4. Auto-search inside the selected folder
        # -----------------------------
        for child in p.iterdir():
            if child.is_dir() and child.name.lower() == "miniengine":
                return str(p)

        # -----------------------------
        # 5. MiniEngine not found
        # -----------------------------
        raise RuntimeError(
            f"[EngineLink] MiniEngine folder NOT found inside: '{raw_path}'\n"
            "Your editor_config.json must point to the folder *containing* the MiniEngine package."
        )

    @staticmethod
    def set_engine_path(path: str):
        cfg = ThemeManager.load_config()
        cfg["engine_path"] = path
        ThemeManager.save_config(cfg)
