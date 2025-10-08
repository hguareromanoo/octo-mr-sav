# LangGraph Documentation

*Comprehensive guide to LangGraph - Build resilient language agents as graphs*

*Fetched from Context7 MCP on 2025-01-17*

## Overview

LangGraph is a low-level orchestration framework for building, managing, and deploying long-running, stateful agents and multi-agent workflows. It provides durable execution, comprehensive memory, human-in-the-loop capabilities, and production-ready deployment for complex agent workflows.

### Key Features

- **Stateful Execution**: Maintain state across multiple interactions
- **Multi-Agent Support**: Coordinate multiple agents working together
- **Durable Execution**: Reliable execution with checkpointing and recovery
- **Human-in-the-Loop**: Built-in support for human intervention
- **Graph-Based Workflows**: Visual and intuitive workflow design
- **Production Ready**: Deploy at scale with comprehensive monitoring
- **LangChain Integration**: Seamless integration with LangChain ecosystem

## Installation

### Python Installation

```bash
# Core LangGraph package
pip install -U langgraph

# With specific LangChain providers
pip install -U langgraph "langchain[anthropic]"
pip install -U langgraph "langchain[openai]"

# With memory support (PostgreSQL)
pip install -U langgraph langsmith

# Development environment
pip install -U "langgraph-cli[inmem]"
```

### JavaScript Installation

```bash
# Core packages
npm install @langchain/langgraph @langchain/core

# With specific providers
npm install @langchain/langgraph @langchain/anthropic
npm install @langchain/langgraph @langchain/openai

# Package manager alternatives
yarn add @langchain/langgraph @langchain/core zod
pnpm add @langchain/langgraph @langchain/core zod
bun add @langchain/langgraph @langchain/core zod
```

### Ecosystem Packages

```bash
# Python ecosystem
pip install -U langgraph-supervisor      # Multi-agent supervision
pip install -U langgraph-swarm          # Agent swarms
pip install -U langchain-mcp-adapters   # MCP integration
pip install -U langmem                  # Memory management
pip install -U agentevals               # Agent evaluation

# JavaScript ecosystem
npm install @langchain/langgraph-supervisor
npm install @langchain/langgraph-swarm
npm install @langchain/mcp-adapters
npm install agentevals
```

## Core Concepts

### 1. State

State represents the data that flows through your graph. It's shared between all nodes and persists across executions.

```python
from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages

class State(TypedDict):
    messages: Annotated[list, add_messages]
    user_info: dict
    counter: int
```


### 2. Nodes

Nodes are functions that operate on the state. They receive the current state and return updates.

```python
def chatbot_node(state: State):
    # Process the state and return updates
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

def tool_node(state: State):
    # Execute tools and return results
    results = execute_tools(state["messages"])
    return {"messages": results}
```



### 3. Edges

Edges define the flow between nodes. They can be static or conditional.

```python
from langgraph.graph import StateGraph, START, END

# Static edges
graph.add_edge("node_a", "node_b")
graph.add_edge("node_b", END)

# Conditional edges
def should_continue(state: State):
    if len(state["messages"]) > 10:
        return "end"
    return "continue"

graph.add_conditional_edges(
    "node_a",
    should_continue,
    {"continue": "node_b", "end": END}
)
```


### 4. Graph Construction

Build graphs using the StateGraph class:

```python
from langgraph.graph import StateGraph, START, END
from langchain.chat_models import init_chat_model

class State(TypedDict):
    messages: Annotated[list, add_messages]

# Initialize components
llm = init_chat_model("anthropic:claude-3-5-sonnet-latest")
graph_builder = StateGraph(State)

# Define nodes
def chatbot(state: State):
    return {"messages": [llm.invoke(state["messages"])]}

# Build graph
graph_builder.add_node("chatbot", chatbot)
graph_builder.add_edge(START, "chatbot")
graph_builder.add_edge("chatbot", END)

# Compile
graph = graph_builder.compile()
```
## Building Agents

### Simple ReAct Agent

```python
from langgraph.prebuilt import create_react_agent

def get_weather(city: str) -> str:
    """Get weather for a given city."""
    return f"It's always sunny in {city}!"

agent = create_react_agent(
    model="anthropic:claude-3-5-sonnet-latest",
    tools=[get_weather],
    prompt="You are a helpful assistant"
)

# Run the agent
result = agent.invoke({
    "messages": [{"role": "user", "content": "what is the weather in sf"}]
})
```

### Dynamic Prompts

```python
from langchain_core.messages import AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.prebuilt.chat_agent_executor import AgentState

def dynamic_prompt(state: AgentState, config: RunnableConfig) -> list[AnyMessage]:
    user_name = config["configurable"].get("user_name")
    system_msg = f"You are a helpful assistant. Address the user as {user_name}."
    return [{"role": "system", "content": system_msg}] + state["messages"]

agent = create_react_agent(
    model="anthropic:claude-3-5-sonnet-latest",
    tools=[get_weather],
    prompt=dynamic_prompt
)

agent.invoke(
    {"messages": [{"role": "user", "content": "what is the weather in sf"}]},
    config={"configurable": {"user_name": "John Smith"}}
)
```

### Model Configuration

```python
from langchain.chat_models import init_chat_model
from langgraph.prebuilt import create_react_agent

model = init_chat_model(
    "anthropic:claude-3-5-sonnet-latest",
    temperature=0
)

agent = create_react_agent(
    model=model,
    tools=[get_weather],
)
```

## Memory and Persistence

### In-Memory Checkpointing

```python
from langgraph.checkpoint.memory import MemorySaver

# Create checkpointer
checkpointer = MemorySaver()

# Compile graph with checkpointer
graph = graph_builder.compile(checkpointer=checkpointer)

# Use with thread ID
config = {"configurable": {"thread_id": "1"}}

result1 = graph.invoke(
    {"messages": [{"role": "user", "content": "hi! I'm bob"}]},
    config
)

result2 = graph.invoke(
    {"messages": [{"role": "user", "content": "what's my name?"}]},
    config
)
```

### PostgreSQL Persistence

```python
from langgraph.checkpoint.postgres import PostgresSaver

DB_URI = "postgresql://postgres:postgres@localhost:5442/postgres?sslmode=disable"

with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
    # Setup database tables (run once)
    checkpointer.setup()
    
    graph = builder.compile(checkpointer=checkpointer)
    
    config = {"configurable": {"thread_id": "1"}}
    
    for chunk in graph.stream(
        {"messages": [{"role": "user", "content": "hi! I'm bob"}]},
        config,
        stream_mode="values"
    ):
        chunk["messages"][-1].pretty_print()
```


### Async PostgreSQL

```python
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

DB_URI = "postgresql://postgres:postgres@localhost:5442/postgres?sslmode=disable"

async with AsyncPostgresSaver.from_conn_string(DB_URI) as checkpointer:
    # await checkpointer.setup()

    async def call_model(state: MessagesState):
        response = await model.ainvoke(state["messages"])
        return {"messages": response}

    builder = StateGraph(MessagesState)
    builder.add_node(call_model)
    builder.add_edge(START, "call_model")

    graph = builder.compile(checkpointer=checkpointer)

    config = {"configurable": {"thread_id": "1"}}

    async for chunk in graph.astream(
        {"messages": [{"role": "user", "content": "hi! I'm bob"}]},
        config,
        stream_mode="values"
    ):
        chunk["messages"][-1].pretty_print()
```

## Multi-Agent Systems

### Agent Handoffs

```python
from typing import Annotated
from langchain_core.tools import tool, InjectedToolCallId
from langgraph.prebuilt import create_react_agent, InjectedState
from langgraph.graph import StateGraph, START, MessagesState
from langgraph.types import Command

def create_handoff_tool(*, agent_name: str, description: str | None = None):
    name = f"transfer_to_{agent_name}"
    description = description or f"Transfer to {agent_name}"
    
    @tool(name, description=description)
    def handoff_tool(
        state: Annotated[MessagesState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        tool_message = {
            "role": "tool",
            "content": f"Successfully transferred to {agent_name}",
            "name": name,
            "tool_call_id": tool_call_id,
        }
        return Command(
            goto=agent_name,
            update={"messages": state["messages"] + [tool_message]},
            graph=Command.PARENT,
        )
    return handoff_tool

# Create handoff tools
transfer_to_hotel_assistant = create_handoff_tool(
    agent_name="hotel_assistant",
    description="Transfer user to the hotel-booking assistant.",
)
transfer_to_flight_assistant = create_handoff_tool(
    agent_name="flight_assistant",
    description="Transfer user to the flight-booking assistant.",
)

# Define agents
flight_assistant = create_react_agent(
    model="anthropic:claude-3-5-sonnet-latest",
    tools=[book_flight, transfer_to_hotel_assistant],
    prompt="You are a flight booking assistant",
    name="flight_assistant"
)

hotel_assistant = create_react_agent(
    model="anthropic:claude-3-5-sonnet-latest",
    tools=[book_hotel, transfer_to_flight_assistant],
    prompt="You are a hotel booking assistant",
    name="hotel_assistant"
)

# Define multi-agent graph
multi_agent_graph = (
    StateGraph(MessagesState)
    .add_node(flight_assistant)
    .add_node(hotel_assistant)
    .add_edge(START, "flight_assistant")
    .compile()
)
```

## Development Tools

### LangGraph CLI

```bash
# Install CLI
pip install langgraph-cli
npm install -g @langchain/langgraph-cli

# Create new project
npx @langchain/langgraph-cli new --template=new-langgraph-project-typescript my-project

# Local development
langgraph dev
npm run langgraph dev

# With tunnel (for Safari compatibility)
langgraph dev --tunnel
```

### LangGraph Studio

LangGraph Studio provides a visual interface for developing and debugging graphs:

1. Install the CLI with in-memory support:
   ```bash
   pip install -U "langgraph-cli[inmem]"
   ```

2. Start the development server:
   ```bash
   langgraph dev
   ```

3. Open LangGraph Studio and connect to your local server

### Configuration Files

#### Python Project Structure

```
my-app/
├── my_agent/
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── tools.py
│   │   ├── nodes.py
│   │   └── state.py
│   ├── requirements.txt
│   ├── __init__.py
│   └── agent.py
└── .env
```

#### LangGraph Configuration (`langgraph.json`)

```json
{
  "dependencies": ["langchain_openai", "./your_package"],
  "graphs": {
    "my_graph": "./your_package/file.py:graph"
  },
  "env": "./.env",
  "python_version": "3.11",
  "pip_config_file": "./pip.conf",
  "dockerfile_lines": []
}
```

#### Package Configuration (`pyproject.toml`)

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "my-agent"
version = "0.0.1"
description = "An excellent agent build for LangGraph Platform."
authors = [
    {name = "Your Name", email = "you@example.com"}
]
license = {text = "MIT"}
readme = "README.md"
requires-python = ">=3.9"
dependencies = [
    "langgraph>=0.2.0",
    "langchain-anthropic>=0.1.3"
]

[tool.hatch.build.targets.wheel]
packages = ["my_agent"]
```

#### JavaScript Configuration (`package.json`)

```json
{
  "name": "langgraphjs-starter",
  "packageManager": "yarn@1.22.22",
  "dependencies": {
    "@langchain/community": "^0.2.31",
    "@langchain/core": "^0.2.31",
    "@langchain/langgraph": "^0.2.0",
    "@langchain/openai": "^0.2.8"
  }
}
```

## Advanced Features

### Functional API

LangGraph provides a functional API with decorators for workflows:

```python
from langgraph.func import entrypoint
from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()

@entrypoint(checkpointer=checkpointer)
def workflow(x: int) -> dict:
    result = graph.invoke({"foo": x})
    return {"bar": result["foo"]}

# Execute the workflow
config = {"configurable": {"thread_id": str(uuid.uuid4())}}
print(workflow.invoke(5, config=config))  # Output: {'bar': 10}
```

```typescript
import { entrypoint, MemorySaver } from "@langchain/langgraph";

const checkpointer = new MemorySaver();

const workflow = entrypoint(
  { checkpointer, name: "workflow" },
  async (x: number) => {
    const result = await graph.invoke({ foo: x });
    return { bar: result.foo };
  }
);

const config = { configurable: { thread_id: uuidv4() } };
console.log(await workflow.invoke(5, config));
```

### Human-in-the-Loop

```python
from langgraph.prebuilt import HumanInterrupt

def human_review_node(state):
    # Pause execution for human review
    raise HumanInterrupt("Please review the generated content")

# Add to graph
graph_builder.add_node("human_review", human_review_node)
```

### Streaming

```python
# Stream graph execution
for chunk in graph.stream(
    {"messages": [{"role": "user", "content": "Hello"}]},
    config,
    stream_mode="values"
):
    print(chunk)

# Async streaming
async for chunk in graph.astream(
    {"messages": [{"role": "user", "content": "Hello"}]},
    config,
    stream_mode="values"
):
    print(chunk)
```

### MCP Integration

```bash
# Install MCP adapters
pip install langchain-mcp-adapters
npm install @langchain/mcp-adapters
```

## Deployment

### Environment Variables

```bash
# .env file
MY_ENV_VAR_1=foo
MY_ENV_VAR_2=bar
OPENAI_API_KEY=sk-your-key
ANTHROPIC_API_KEY=your-key
```

### Requirements

```txt
# requirements.txt
langgraph
langchain_anthropic
tavily-python
langchain_community
langchain_openai
```

### Local Development

```bash
# Install dependencies
pip install -e .

# Start development server
langgraph dev
```

## Best Practices

### 1. State Design

- Keep state minimal and focused
- Use proper type annotations
- Consider state versioning for production

### 2. Node Design

- Make nodes pure functions when possible
- Handle errors gracefully
- Use appropriate logging

### 3. Error Handling

```python
from langgraph.errors import GraphValueError

def safe_node(state):
    try:
        # Node logic here
        return {"result": process_data(state)}
    except Exception as e:
        raise GraphValueError(f"Node failed: {e}")
```

### 4. Testing

```python
def test_graph():
    # Test individual nodes
    result = my_node(test_state)
    assert result["expected_key"] == "expected_value"
    
    # Test full graph
    final_result = graph.invoke(test_input)
    assert final_result["messages"][-1].content == "expected_response"
```

### 5. Performance

- Use async operations where possible
- Implement proper checkpointing
- Monitor resource usage
- Use streaming for long-running operations

## Common Patterns

### 1. ReAct Agent

```python
agent = create_react_agent(
    model="anthropic:claude-3-5-sonnet-latest",
    tools=[search_tool, calculator_tool],
    prompt="You are a helpful research assistant"
)
```

### 2. Supervisor Pattern

```python
from langgraph.prebuilt import create_function_calling_executor

supervisor = create_function_calling_executor(
    tools=[agent1, agent2, agent3]
)
```

### 3. Pipeline Pattern

```python
builder = StateGraph(State)
builder.add_node("extract", extract_node)
builder.add_node("transform", transform_node)
builder.add_node("load", load_node)
builder.add_edge("extract", "transform")
builder.add_edge("transform", "load")
```

### 4. Conditional Routing

```python
def route_based_on_intent(state):
    intent = classify_intent(state["messages"][-1])
    if intent == "booking":
        return "booking_agent"
    elif intent == "support":
        return "support_agent"
    else:
        return "general_agent"

builder.add_conditional_edges(
    "classifier",
    route_based_on_intent,
    {
        "booking_agent": "booking_agent",
        "support_agent": "support_agent",
        "general_agent": "general_agent"
    }
)
```

LangGraph provides a powerful foundation for building sophisticated AI agent systems with state management, persistence, and multi-agent coordination capabilities.