from app.agents.base import BaseAgent
from app.core.logging import get_logger

logger = get_logger("syntera.agents.registry")


class AgentRegistry:
    """Central registry maintaining singleton instances of specialized SYNTERA agents."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        """Register an initialized agent instance."""
        if agent.name in self._agents:
            logger.warning(f"Overwriting already registered agent: {agent.name}")
        self._agents[agent.name] = agent
        logger.debug(f"Registered agent: {agent.name}")

    def get(self, name: str) -> BaseAgent | None:
        """Retrieve an agent by name."""
        return self._agents.get(name)

    def has(self, name: str) -> bool:
        """Check if an agent is registered."""
        return name in self._agents

    def list_agents(self) -> list[str]:
        """List all registered agent names."""
        return list(self._agents.keys())

    def get_all(self) -> dict[str, BaseAgent]:
        """Return a copy of all registered agents."""
        return dict(self._agents)


# Global singleton registry instance
agent_registry = AgentRegistry()
