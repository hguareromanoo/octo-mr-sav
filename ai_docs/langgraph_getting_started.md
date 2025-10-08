

# LangGraph Getting Started Guide

*Step-by-step tutorial for building your first LangGraph agents*

*Fetched from Context7 MCP on 2025-01-17*

## Introduction

LangGraph is a library for building stateful, multi-agent applications with LLMs. This guide will walk you through creating your first agents, from simple chatbots to complex multi-agent workflows.

## Prerequisites

Before starting, ensure you have:

1. **LangGraph installed**: See [Installation Guide](./langgraph_installation_guide.md)
2. **API keys configured**: Set up your preferred LLM provider
3. **Basic Python knowledge**

## Step 1: Simple Chatbot

Let's start with a basic chatbot that can have conversations.

### Python Implementation

```python
from typing import Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain.chat_models import init_chat_model
from langchain_core.messages import BaseMessage

# Define the state
class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

# Initialize the model
llm = init_chat_model("anthropic:claude-3-5-sonnet-latest")

# Define the chatbot node
def chatbot(state: State):
    return {"messages": [llm.invoke(state["messages"])]}

# Build the graph
graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)
graph_builder.add_edge(START, "chatbot")
graph_builder.add_edge("chatbot", END)

# Compile the graph
graph = graph_builder.compile()

# Test the chatbot
result = graph.invoke({
    "messages": [{"role": "user", "content": "Hello! What's your name?"}]
})

print(result["messages"][-1].content)
```

## Step 2: Adding Memory

Let's add memory so the chatbot remembers previous conversations.

### Python with Memory

```python
from langgraph.checkpoint.memory import MemorySaver

# Create a checkpointer for memory
checkpointer = MemorySaver()

# Compile graph with memory
graph = graph_builder.compile(checkpointer=checkpointer)

# Create a conversation thread
config = {"configurable": {"thread_id": "conversation-1"}}

# First message
result1 = graph.invoke(
    {"messages": [{"role": "user", "content": "Hi! I'm Alice."}]},
    config
)
print("Bot:", result1["messages"][-1].content)

# Second message - bot should remember Alice
result2 = graph.invoke(
    {"messages": [{"role": "user", "content": "What's my name?"}]},
    config
)
print("Bot:", result2["messages"][-1].content)
```

## Step 3: Adding Tools

Now let's give our chatbot the ability to use tools.

### Python Tool Implementation

```python
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

@tool
def get_weather(city: str) -> str:
    """Get the current weather for a given city."""
    # In a real implementation, you'd call a weather API
    weather_data = {
        "New York": "Sunny, 72°F",
        "London": "Cloudy, 15°C",
        "Tokyo": "Rainy, 18°C"
    }
    return weather_data.get(city, f"Weather data not available for {city}")

@tool
def calculate(expression: str) -> str:
    """Calculate a mathematical expression."""
    try:
        result = eval(expression)
        return f"The result is: {result}"
    except Exception as e:
        return f"Error calculating {expression}: {e}"

# Create an agent with tools
agent = create_react_agent(
    model=llm,
    tools=[get_weather, calculate],
    checkpointer=checkpointer
)

# Test the agent
config = {"configurable": {"thread_id": "agent-conversation"}}

result = agent.invoke(
    {"messages": [{"role": "user", "content": "What's the weather in New York and what's 15 * 23?"}]},
    config
)

for message in result["messages"]:
    if message.type in ["human", "ai"]:
        print(f"{message.type}: {message.content}")
```

## Step 4: Conditional Logic

Let's add conditional logic to route conversations based on user intent.

### Python Conditional Routing

```python
import re
from typing import Literal

class RouterState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    next_node: str

def classify_intent(state: RouterState) -> Literal["weather", "math", "general"]:
    """Classify user intent based on the last message."""
    last_message = state["messages"][-1].content.lower()
    
    if re.search(r"weather|temperature|rain|sunny|cloudy", last_message):
        return "weather"
    elif re.search(r"calculate|math|\+|\-|\*|\/|\d+", last_message):
        return "math"
    else:
        return "general"

def weather_specialist(state: RouterState):
    """Specialized weather assistant."""
    system_msg = "You are a weather specialist. Focus on weather-related queries."
    messages = [{"role": "system", "content": system_msg}] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}

def math_specialist(state: RouterState):
    """Specialized math assistant."""
    system_msg = "You are a math specialist. Help with calculations and math problems."
    messages = [{"role": "system", "content": system_msg}] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}

def general_assistant(state: RouterState):
    """General purpose assistant."""
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

# Build conditional graph
router_builder = StateGraph(RouterState)
router_builder.add_node("weather_specialist", weather_specialist)
router_builder.add_node("math_specialist", math_specialist)
router_builder.add_node("general_assistant", general_assistant)

# Add conditional edges
router_builder.add_conditional_edges(
    START,
    classify_intent,
    {
        "weather": "weather_specialist",
        "math": "math_specialist",
        "general": "general_assistant"
    }
)

router_builder.add_edge("weather_specialist", END)
router_builder.add_edge("math_specialist", END)
router_builder.add_edge("general_assistant", END)

router_graph = router_builder.compile()

# Test routing
test_queries = [
    "What's the weather like today?",
    "Calculate 42 * 17",
    "Tell me a joke"
]

for query in test_queries:
    result = router_graph.invoke({
        "messages": [{"role": "user", "content": query}]
    })
    print(f"Query: {query}")
    print(f"Response: {result['messages'][-1].content}\n")
```

## Step 5: Multi-Agent Workflow

Let's create a more complex workflow with multiple agents working together.

### Python Multi-Agent System

```python
from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated, Literal

class WorkflowState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    research_complete: bool
    summary_complete: bool
    current_topic: str

def research_agent(state: WorkflowState):
    """Research agent that gathers information."""
    topic = state.get("current_topic", "general topic")
    research_prompt = f"""You are a research specialist. Research information about: {topic}
    
    Provide detailed, factual information with key points and insights."""
    
    messages = [
        {"role": "system", "content": research_prompt},
        {"role": "user", "content": f"Research: {topic}"}
    ]
    
    response = llm.invoke(messages)
    return {
        "messages": [response],
        "research_complete": True
    }

def summary_agent(state: WorkflowState):
    """Summary agent that creates concise summaries."""
    if not state.get("research_complete", False):
        return {"messages": [{"role": "assistant", "content": "Research not yet complete."}]}
    
    # Get the research content
    research_content = ""
    for msg in state["messages"]:
        if msg.type == "ai":
            research_content = msg.content
            break
    
    summary_prompt = f"""You are a summary specialist. Create a concise, well-structured summary.
    
    Research content to summarize:
    {research_content}"""
    
    messages = [{"role": "system", "content": summary_prompt}]
    response = llm.invoke(messages)
    
    return {
        "messages": [response],
        "summary_complete": True
    }

def extract_topic(state: WorkflowState):
    """Extract the topic from user message."""
    last_message = state["messages"][-1].content
    # Simple topic extraction - in practice, you might use NLP
    return {"current_topic": last_message}

def should_summarize(state: WorkflowState) -> Literal["summarize", "end"]:
    """Decide whether to create a summary."""
    if state.get("research_complete", False) and not state.get("summary_complete", False):
        return "summarize"
    return "end"

# Build multi-agent workflow
workflow_builder = StateGraph(WorkflowState)
workflow_builder.add_node("extract_topic", extract_topic)
workflow_builder.add_node("research_agent", research_agent)
workflow_builder.add_node("summary_agent", summary_agent)

# Define the flow
workflow_builder.add_edge(START, "extract_topic")
workflow_builder.add_edge("extract_topic", "research_agent")
workflow_builder.add_conditional_edges(
    "research_agent",
    should_summarize,
    {
        "summarize": "summary_agent",
        "end": END
    }
)
workflow_builder.add_edge("summary_agent", END)

workflow_graph = workflow_builder.compile(checkpointer=MemorySaver())

# Test multi-agent workflow
config = {"configurable": {"thread_id": "workflow-1"}}

result = workflow_graph.invoke(
    {"messages": [{"role": "user", "content": "Climate change impacts on agriculture"}]},
    config
)

print("Research Results:")
for i, message in enumerate(result["messages"]):
    if message.type == "ai":
        print(f"Agent {i}: {message.content[:200]}...")
```

## Step 6: Streaming Responses

For better user experience, let's add streaming capabilities.

### Python Streaming

```python
# Streaming with basic graph
config = {"configurable": {"thread_id": "stream-test"}}

print("Streaming response:")
for chunk in graph.stream(
    {"messages": [{"role": "user", "content": "Tell me a story about a robot"}]},
    config,
    stream_mode="values"
):
    if chunk["messages"]:
        last_message = chunk["messages"][-1]
        if hasattr(last_message, 'content'):
            print(last_message.content)

# Streaming with events
print("\nStreaming events:")
async for event in graph.astream_events(
    {"messages": [{"role": "user", "content": "What is LangGraph?"}]},
    config,
    version="v1"
):
    if event["event"] == "on_chat_model_stream":
        content = event["data"]["chunk"].content
        if content:
            print(content, end="", flush=True)
```

## Step 7: Error Handling

Robust applications need proper error handling.

### Python Error Handling

```python
from langgraph.errors import GraphValueError

def safe_llm_call(state: State):
    """LLM call with error handling."""
    try:
        response = llm.invoke(state["messages"])
        return {"messages": [response]}
    except Exception as e:
        error_msg = {
            "role": "assistant",
            "content": f"I apologize, but I encountered an error: {str(e)}. Please try again."
        }
        return {"messages": [error_msg]}

def validate_input(state: State):
    """Validate input before processing."""
    if not state.get("messages"):
        raise GraphValueError("No messages provided")
    
    last_message = state["messages"][-1]
    if not last_message.content.strip():
        raise GraphValueError("Empty message content")
    
    return state

# Build graph with error handling
safe_builder = StateGraph(State)
safe_builder.add_node("validate", validate_input)
safe_builder.add_node("respond", safe_llm_call)
safe_builder.add_edge(START, "validate")
safe_builder.add_edge("validate", "respond")
safe_builder.add_edge("respond", END)

safe_graph = safe_builder.compile()

# Test error handling
try:
    result = safe_graph.invoke({"messages": []})
except GraphValueError as e:
    print(f"Validation error: {e}")
```

## Step 8: Testing Your Agents

Here's how to test your LangGraph applications:

### Python Testing

```python
import pytest
from unittest.mock import Mock, patch

def test_chatbot_response():
    """Test that chatbot returns a response."""
    # Mock the LLM response
    mock_response = Mock()
    mock_response.content = "Hello! I'm an AI assistant."
    
    with patch.object(llm, 'invoke', return_value=mock_response):
        result = graph.invoke({
            "messages": [{"role": "user", "content": "Hello"}]
        })
        
        assert len(result["messages"]) > 0
        assert result["messages"][-1].content == "Hello! I'm an AI assistant."

def test_tool_calling():
    """Test that agent can call tools correctly."""
    result = agent.invoke({
        "messages": [{"role": "user", "content": "What's the weather in London?"}]
    })
    
    # Check that tool was called
    assert any("weather" in msg.content.lower() for msg in result["messages"])

def test_memory_persistence():
    """Test that memory works across conversations."""
    config = {"configurable": {"thread_id": "test-memory"}}
    
    # First conversation
    graph.invoke(
        {"messages": [{"role": "user", "content": "My name is Bob"}]},
        config
    )
    
    # Second conversation should remember
    result = graph.invoke(
        {"messages": [{"role": "user", "content": "What's my name?"}]},
        config
    )
    
    assert "bob" in result["messages"][-1].content.lower()

if __name__ == "__main__":
    test_chatbot_response()
    test_tool_calling()
    test_memory_persistence()
    print("All tests passed!")
```

## Step 9: Production Deployment

### Environment Configuration

```python
# config.py
import os
from pathlib import Path

class Config:
    # Model configuration
    MODEL_PROVIDER = os.getenv("MODEL_PROVIDER", "anthropic")
    MODEL_NAME = os.getenv("MODEL_NAME", "claude-3-5-sonnet-latest")
    
    # Database configuration
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///langgraph.db")
    
    # API keys
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    
    # Application settings
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# production_app.py
import logging
from langgraph.checkpoint.postgres import PostgresSaver
from config import Config

# Setup logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL))
logger = logging.getLogger(__name__)

def create_production_app():
    """Create a production-ready LangGraph application."""
    
    # Use PostgreSQL for production persistence
    checkpointer = PostgresSaver.from_conn_string(Config.DATABASE_URL)
    checkpointer.setup()
    
    # Initialize model
    model = init_chat_model(f"{Config.MODEL_PROVIDER}:{Config.MODEL_NAME}")
    
    # Build your graph here
    graph = build_your_graph(model, checkpointer)
    
    logger.info("Production app created successfully")
    return graph

def build_your_graph(model, checkpointer):
    # Your graph building logic here
    pass
```

## Next Steps

Congratulations! You've learned the fundamentals of LangGraph. Here's what to explore next:

1. **Advanced Patterns**: Explore the [full documentation](./langgraph_documentation.md) for advanced patterns
2. **LangGraph Studio**: Use the visual IDE for complex graph development
3. **Production Deployment**: Learn about scaling and monitoring your agents
4. **Multi-Agent Systems**: Build sophisticated agent collaborations
5. **Custom Tools**: Create specialized tools for your domain

## Common Pitfalls and Solutions

### 1. State Management

**Problem**: State getting corrupted or lost
**Solution**: Use proper type hints and validation

```python
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages

class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Always annotate list fields that should be merged
```

### 2. Memory Issues

**Problem**: Memory not persisting across sessions
**Solution**: Always use the same thread\_id

```python
config = {"configurable": {"thread_id": "user-123"}}
# Use the same config for all calls in a conversation
```

### 3. Tool Calling

**Problem**: Tools not being called correctly
**Solution**: Ensure proper tool definitions and use ReAct agents

```python
@tool
def my_tool(param: str) -> str:
    """Clear description of what the tool does."""
    # Tool implementation
    pass
```

### 4. Error Handling

**Problem**: Unhandled exceptions breaking the flow
**Solution**: Add proper error handling nodes

```python
def error_handler(state: State):
    try:
        # Your logic here
        pass
    except Exception as e:
        return {"messages": [{"role": "assistant", "content": f"Error: {e}"}]}
```

---
