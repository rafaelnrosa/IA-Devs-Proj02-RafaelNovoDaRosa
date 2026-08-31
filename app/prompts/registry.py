import yaml
from pathlib import Path


class ConfigurationError(Exception):
    pass


class PromptRegistry:
    def __init__(self, versions_dir: Path):
        self._prompts: dict[tuple[str, str], dict] = {}
        self._load_all(versions_dir)

    def _load_all(self, versions_dir: Path) -> None:
        for yaml_file in versions_dir.glob("*.yaml"):
            data = yaml.safe_load(yaml_file.read_text(encoding="utf-8"))
            key = (data["id"], data["version"])
            self._prompts[key] = data

    def get(self, prompt_id: str, version: str) -> str:
        key = (prompt_id, version)
        if key not in self._prompts:
            raise ConfigurationError(
                f"Prompt '{prompt_id}' versão '{version}' não encontrado no registry"
            )
        return self._prompts[key]["conteudo_novo"]

    def get_metadata(self, prompt_id: str, version: str) -> dict:
        key = (prompt_id, version)
        if key not in self._prompts:
            raise ConfigurationError(
                f"Prompt '{prompt_id}' versão '{version}' não encontrado"
            )
        return self._prompts[key]
