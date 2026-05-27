"""
ArrowEra Trade - AI Agent Base Classes

Foundation classes for building specialized trading AI agents.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import structlog

logger = structlog.get_logger(__name__)


class AgentStatus(Enum):
    """Agent execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING = "waiting"


@dataclass
class AgentMessage:
    """Message structure for agent communication."""
    content: str
    role: str = "user"  # user, assistant, system
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AgentContext:
    """Context passed to agents during execution."""
    conversation_history: List[AgentMessage] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    tools_available: List[str] = field(default_factory=list)
    memory: Dict[str, Any] = field(default_factory=dict)
    user_id: Optional[str] = None
    session_id: Optional[str] = None


@dataclass
class AgentResult:
    """Result from agent execution."""
    success: bool
    output: Any
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    tokens_used: int = 0
    cost_usd: float = 0.0
    duration_ms: int = 0


class BaseTool(ABC):
    """Base class for agent tools."""
    
    name: str
    description: str
    parameters: Dict[str, Any]
    
    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        """Execute the tool with given parameters."""
        pass
    
    def to_schema(self) -> Dict[str, Any]:
        """Convert tool to OpenAI function schema."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class BaseAgent(ABC):
    """
    Abstract base class for all AI agents.
    
    Provides common functionality for:
    - LLM interaction
    - Tool calling
    - Memory management
    - Context handling
    - Error handling
    - Logging and monitoring
    """
    
    name: str = "base_agent"
    description: str = "Base agent class"
    version: str = "1.0.0"
    
    def __init__(
        self,
        llm_provider: str = "openai",
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        tools: Optional[List[BaseTool]] = None,
        verbose: bool = False,
    ):
        self.llm_provider = llm_provider
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.tools = tools or []
        self.verbose = verbose
        self.context = AgentContext()
        self.logger = structlog.get_logger(f"agent.{self.name}")
    
    @abstractmethod
    async def process(self, input_data: Any, context: AgentContext) -> AgentResult:
        """
        Process input and generate response.
        
        This is the main entry point for agent execution.
        Must be implemented by subclasses.
        """
        pass
    
    async def chat(self, message: str, context: Optional[AgentContext] = None) -> AgentResult:
        """Simple chat interface."""
        if context:
            self.context = context
        
        msg = AgentMessage(content=message, role="user")
        self.context.conversation_history.append(msg)
        
        return await self.process(message, self.context)
    
    def add_tool(self, tool: BaseTool) -> None:
        """Add a tool to the agent."""
        self.tools.append(tool)
        self.logger.info("Tool added", tool_name=tool.name)
    
    def remove_tool(self, tool_name: str) -> None:
        """Remove a tool from the agent."""
        self.tools = [t for t in self.tools if t.name != tool_name]
        self.logger.info("Tool removed", tool_name=tool_name)
    
    def get_tools_schema(self) -> List[Dict[str, Any]]:
        """Get schema for all registered tools."""
        return [tool.to_schema() for tool in self.tools]
    
    async def execute_tool(self, tool_name: str, **kwargs) -> Any:
        """Execute a registered tool by name."""
        tool = next((t for t in self.tools if t.name == tool_name), None)
        if not tool:
            raise ValueError(f"Tool not found: {tool_name}")
        
        self.logger.debug("Executing tool", tool_name=tool_name, params=kwargs)
        return await tool.execute(**kwargs)
    
    def update_memory(self, key: str, value: Any) -> None:
        """Update agent memory."""
        self.context.memory[key] = value
    
    def get_from_memory(self, key: str, default: Any = None) -> Any:
        """Retrieve value from agent memory."""
        return self.context.memory.get(key, default)
    
    def clear_memory(self) -> None:
        """Clear agent memory."""
        self.context.memory.clear()
    
    def add_to_context(self, key: str, value: Any) -> None:
        """Add variable to context."""
        self.context.variables[key] = value
    
    def get_context(self, key: str, default: Any = None) -> Any:
        """Get variable from context."""
        return self.context.variables.get(key, default)
    
    async def _call_llm(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Call LLM provider with messages.
        
        This should be overridden by subclasses to support different providers.
        """
        # Placeholder - implement in subclass
        raise NotImplementedError("LLM calling not implemented")
    
    def _parse_llm_response(self, response: Dict[str, Any]) -> AgentResult:
        """Parse LLM response into AgentResult."""
        # Placeholder - implement in subclass
        return AgentResult(
            success=True,
            output=response.get("content", ""),
            metadata=response,
        )


class AgentOrchestrator:
    """
    Orchestrates multiple agents in workflows.
    
    Supports:
    - Sequential execution
    - Parallel execution
    - Conditional branching
    - Event-driven triggers
    """
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.logger = structlog.get_logger("orchestrator")
    
    def register_agent(self, name: str, agent: BaseAgent) -> None:
        """Register an agent with the orchestrator."""
        self.agents[name] = agent
        self.logger.info("Agent registered", agent_name=name)
    
    def get_agent(self, name: str) -> Optional[BaseAgent]:
        """Get a registered agent by name."""
        return self.agents.get(name)
    
    async def execute(
        self,
        agent_name: str,
        input_data: Any,
        context: Optional[AgentContext] = None
    ) -> AgentResult:
        """Execute a registered agent."""
        agent = self.get_agent(agent_name)
        if not agent:
            return AgentResult(
                success=False,
                output=None,
                error=f"Agent not found: {agent_name}",
            )
        
        self.logger.info("Executing agent", agent_name=agent_name)
        return await agent.process(input_data, context or AgentContext())


__all__ = [
    "AgentStatus",
    "AgentMessage",
    "AgentContext",
    "AgentResult",
    "BaseTool",
    "BaseAgent",
    "AgentOrchestrator",
]
