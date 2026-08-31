ALLOWED_TOOLS = {"financial_api_tool", "rag_retrieve", "generate_report"}


class ToolRegistry:
    def is_allowed(self, tool_name: str) -> bool:
        return tool_name in ALLOWED_TOOLS

    def get_allowed(self) -> set[str]:
        return ALLOWED_TOOLS.copy()


tool_registry = ToolRegistry()
