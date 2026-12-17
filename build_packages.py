"""Build standalone integrations from the shared sample and local helpers."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name, base, files in [
        ("datapilot-skill", "codex", {
            "datapilot/SKILL.md": None,
            "datapilot/agents/openai.yaml": None,
            "datapilot/scripts/pilot.py": None,
            "datapilot/scripts/requirements.txt": None,
            "datapilot/scripts/engine.py": "engine.py",
            "datapilot/scripts/exports.py": "exports.py",
            "datapilot/assets/retail.csv": "sample/retail.csv",
        }),
        ("DataPilot-ChatGPT", "chatgpt", {
            "plugin.json": None,
            "skills/datapilot/SKILL.md": None,
            "skills/datapilot/assets/retail.csv": "sample/retail.csv",
        }),
    ]:
        archive = destination / (name + ".zip")
        with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
            for member, shared in files.items():
                source = ROOT / shared if shared else ROOT / "integrations" / base / member
                bundle.write(source, member)
        print(archive)


if __name__ == "__main__":
    build(ROOT / "dist")
