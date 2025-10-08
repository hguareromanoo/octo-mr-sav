# Pydantic AI Documentation

*Fetched from Context7 MCP on 2025-01-17*

## Overview

Pydantic AI is a Python agent framework designed to simplify building production-grade applications with Generative AI, bringing a FastAPI-like developer experience to GenAI development. It leverages Pydantic for type-safe, structured responses and offers model-agnostic support for building robust LLM-powered applications.

## Installation Options

### Core Installation
```bash
# Install the main pydantic-ai package
pip install pydantic-ai
# or
uv add pydantic-ai
```

### Slim Installation with Specific Providers
```bash
# Install slim version with OpenAI support
pip install "pydantic-ai-slim[openai]"

# Install slim version with multiple providers
pip install "pydantic-ai-slim[openai,vertexai,logfire]"

# Install slim version with Anthropic support
pip install "pydantic-ai-slim[anthropic]"

# Install slim version with Google support
pip install "pydantic-ai-slim[google]"

# Install slim version with other providers
pip install "pydantic-ai-slim[mistral]"
pip install "pydantic-ai-slim[groq]"
pip install "pydantic-ai-slim[cohere]"
pip install "pydantic-ai-slim[huggingface]"
pip install "pydantic-ai-slim[bedrock]"
```

### With Examples
```bash
# Install with examples
pip install "pydantic-ai[examples]"
```

### With Optional Features
```bash
# Install with Logfire integration
pip install "pydantic-ai-slim[logfire]"

# Install with MCP (Model Context Protocol) support
pip install "pydantic-ai-slim[mcp]"

# Install with retry functionality
pip install "pydantic-ai-slim[retries]"

# Install with AG-UI support
pip install "pydantic-ai-slim[ag-ui]"
pip install uvicorn

# Install with A2A protocol support
pip install "pydantic-ai-slim[a2a]"

# Install with common tools
pip install "pydantic-ai-slim[duckduckgo]"
pip install "pydantic-ai-slim[tavily]"
```

## Basic Usage

### Simple Agent Example
```python
from pydantic_ai import Agent

# Define a very simple agent including the model to use
agent = Agent(
    'anthropic:claude-sonnet-4-0',
    # Register static instructions using a keyword argument to the agent
    instructions='Be concise, reply with one sentence.',
)

# Run the agent synchronously, conducting a conversation with the LLM
result = agent.run_sync('Where does "hello world" come from?')
print(result.output)
# The first known use of "hello, world" was in a 1974 textbook about the C programming language.
```

### Agent with Multiple Interaction Methods
```python
from pydantic_ai import Agent

agent = Agent('openai:gpt-4o')

# Synchronous execution
result_sync = agent.run_sync('What is the capital of Italy?')
print(result_sync.output)
# The capital of Italy is Rome.

async def main():
    # Asynchronous execution
    result = await agent.run('What is the capital of France?')
    print(result.output)
    # The capital of France is Paris.

    # Streaming execution
    async with agent.run_stream('What is the capital of the UK?') as response:
        async for text in response.stream_text():
            print(text)
            # The capital of
            # The capital of the UK is
            # The capital of the UK is London.
```

## Advanced Features

### Structured Output with Pydantic Models
```python
from pydantic import BaseModel, Field
from pydantic_ai import Agent

class Box(BaseModel):
    width: int
    height: int
    depth: int
    units: str

agent = Agent(
    'openai:gpt-4o-mini',
    output_type=[Box, str],  # Can return either Box or string
    system_prompt=(
        "Extract me the dimensions of a box, "
        "if you can't extract all data, ask the user to try again."
    ),
)

result = agent.run_sync('The box is 10x20x30')
print(result.output)
# Please provide the units for the dimensions (e.g., cm, in, m).

result = agent.run_sync('The box is 10x20x30 cm')
print(result.output)
# width=10 height=20 depth=30 units='cm'
```

### Bank Support Agent with Dependencies and Tools
```python
from dataclasses import dataclass
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from bank_database import DatabaseConn

@dataclass
class SupportDependencies:
    customer_id: int
    db: DatabaseConn

class SupportOutput(BaseModel):
    support_advice: str = Field(description='Advice returned to the customer')
    block_card: bool = Field(description="Whether to block the customer's card")
    risk: int = Field(description='Risk level of query', ge=0, le=10)

# Agent with typed dependencies and output
support_agent = Agent(
    'openai:gpt-5',
    deps_type=SupportDependencies,
    output_type=SupportOutput,
    instructions=(
        'You are a support agent in our bank, give the '
        'customer support and judge the risk level of their query.'
    ),
)

# Dynamic instructions using dependencies
@support_agent.instructions
async def add_customer_name(ctx: RunContext[SupportDependencies]) -> str:
    customer_name = await ctx.deps.db.customer_name(id=ctx.deps.customer_id)
    return f"The customer's name is {customer_name!r}"

# Tool function accessible to the LLM
@support_agent.tool
async def customer_balance(
    ctx: RunContext[SupportDependencies], include_pending: bool
) -> float:
    """Returns the customer's current account balance."""
    balance = await ctx.deps.db.customer_balance(
        id=ctx.deps.customer_id,
        include_pending=include_pending,
    )
    return balance

async def main():
    deps = SupportDependencies(customer_id=123, db=DatabaseConn())
    result = await support_agent.run('What is my balance?', deps=deps)
    print(result.output)
    # support_advice='Hello John, your current account balance, including pending transactions, is $123.45.' block_card=False risk=1
```

### Agent with Static and Dynamic Instructions
```python
from datetime import date
from pydantic_ai import Agent, RunContext

agent = Agent(
    'openai:gpt-4o',
    deps_type=str,
    instructions="Use the customer's name while replying to them.",  # Static instructions
)

@agent.instructions  # Dynamic instructions
def add_the_users_name(ctx: RunContext[str]) -> str:
    return f"The user's name is {ctx.deps}."

@agent.instructions
def add_the_date() -> str:
    return f'The date is {date.today()}.'

result = agent.run_sync('What is the date?', deps='Frank')
print(result.output)
```

## Model Integration

### Model Initialization Examples
```python
# By string identifier
from pydantic_ai import Agent

# Anthropic
agent = Agent('anthropic:claude-3-5-sonnet-latest')

# OpenAI
agent = Agent('openai:gpt-4o')

# Google Gemini
agent = Agent('gemini-1.5-pro')

# Groq
agent = Agent('groq:llama-3.3-70b-versatile')
```

### Custom Model Configuration
```python
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai import Agent, ModelSettings

# Configure specific models with settings
openai_model = OpenAIChatModel(
    'gpt-4o',
    settings=ModelSettings(temperature=0.7, max_tokens=1000)
)
anthropic_model = AnthropicModel(
    'claude-3-5-sonnet-latest',
    settings=ModelSettings(temperature=0.2, max_tokens=1000)
)

# Fallback model for reliability
fallback_model = FallbackModel(openai_model, anthropic_model)
agent = Agent(fallback_model)
```

### Google Model with API Key
```python
from pydantic_ai import Agent
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

provider = GoogleProvider(api_key='your-api-key')
model = GoogleModel('gemini-1.5-flash', provider=provider)
agent = Agent(model)
```

## Tools and Integration

### DuckDuckGo Search Tool
```python
from pydantic_ai import Agent
from pydantic_ai.common_tools.duckduckgo import duckduckgo_search_tool

agent = Agent(
    'openai:o3-mini',
    tools=[duckduckgo_search_tool()],
    system_prompt='Search DuckDuckGo for the given query and return the results.',
)

result = agent.run_sync(
    'Can you list the top five highest-grossing animated films of 2025?'
)
print(result.output)
```

### Tavily Search Tool
```python
import os
from pydantic_ai import Agent
from pydantic_ai.common_tools.tavily import tavily_search_tool

api_key = os.getenv('TAVILY_API_KEY')
agent = Agent(
    'openai:o3-mini',
    tools=[tavily_search_tool(api_key)],
    system_prompt='Search Tavily for the given query and return the results.',
)

result = agent.run_sync('Tell me the top news in the GenAI world, give me links.')
print(result.output)
```

### Built-in Tools
```python
from pydantic_ai import Agent, WebSearchTool, UrlContextTool, WebSearchUserLocation

# Web Search Tool with configuration
agent = Agent(
    'anthropic:claude-sonnet-4-0',
    builtin_tools=[
        WebSearchTool(
            search_context_size='high',
            user_location=WebSearchUserLocation(
                city='San Francisco',
                country='US',
                region='CA',
                timezone='America/Los_Angeles',
            ),
            blocked_domains=['example.com', 'spam-site.net'],
            max_uses=5,
        )
    ],
)

# URL Context Tool
agent = Agent('google-gla:gemini-2.5-flash', builtin_tools=[UrlContextTool()])
result = agent.run_sync('What is this? https://ai.pydantic.dev')
```

### LangChain Integration
```python
from langchain_community.tools import DuckDuckGoSearchRun
from pydantic_ai import Agent
from pydantic_ai.ext.langchain import tool_from_langchain

# Single tool integration
search = DuckDuckGoSearchRun()
search_tool = tool_from_langchain(search)

agent = Agent(
    'google-gla:gemini-2.0-flash',
    tools=[search_tool],
)

# Toolkit integration
from langchain_community.agent_toolkits import SlackToolkit
from pydantic_ai.ext.langchain import LangChainToolset

toolkit = SlackToolkit()
toolset = LangChainToolset(toolkit.get_tools())

agent = Agent('openai:gpt-4o', toolsets=[toolset])
```

## MCP (Model Context Protocol) Integration

### MCP Client Setup
```bash
pip install "pydantic-ai-slim[mcp]"
```

### Connect to MCP Server
```python
from pydantic_ai import Agent
from pydantic_ai.mcp import MCPServerStreamableHTTP

server = MCPServerStreamableHTTP('http://localhost:8000/mcp')
agent = Agent('openai:gpt-4o', toolsets=[server])

async def main():
    async with agent:
        result = await agent.run('What is 7 plus 5?')
    print(result.output)
    # The answer is 12.
```

### MCP Server Example
```python
from mcp.server.fastmcp import FastMCP

app = FastMCP()

@app.tool()
def add(a: int, b: int) -> int:
    return a + b

if __name__ == '__main__':
    app.run(transport='streamable-http')
```

## Temporal Integration (Durable Execution)

```python
import uuid
from temporalio import workflow
from temporalio.client import Client
from temporalio.worker import Worker
from pydantic_ai import Agent
from pydantic_ai.durable_exec.temporal import (
    AgentPlugin,
    PydanticAIPlugin,
    TemporalAgent,
)

agent = Agent(
    'gpt-5',
    instructions="You're an expert in geography.",
    name='geography',
)

temporal_agent = TemporalAgent(agent)

@workflow.defn
class GeographyWorkflow:
    @workflow.run
    async def run(self, prompt: str) -> str:
        result = await temporal_agent.run(prompt)
        return result.output

async def main():
    client = await Client.connect(
        'localhost:7233',
        plugins=[PydanticAIPlugin()],
    )

    async with Worker(
        client,
        task_queue='geography',
        workflows=[GeographyWorkflow],
        plugins=[AgentPlugin(temporal_agent)],
    ):
        output = await client.execute_workflow(
            GeographyWorkflow.run,
            args=['What is the capital of Mexico?'],
            id=f'geography-{uuid.uuid4()}',
            task_queue='geography',
        )
        print(output)
        # Mexico City (Ciudad de México, CDMX)
```

## Running Examples

### Setup Environment Variables
```bash
# OpenAI
export OPENAI_API_KEY=your-api-key

# Google Gemini
export GEMINI_API_KEY=your-api-key
```

### Run Examples
```bash
# Run with default model
python -m pydantic_ai_examples.pydantic_model

# Run with specific model
PYDANTIC_AI_MODEL=gemini-1.5-pro python -m pydantic_ai_examples.pydantic_model

# Run with zero setup using uv
OPENAI_API_KEY='your-api-key' \
  uv run --with "pydantic-ai[examples]" \
  -m pydantic_ai_examples.pydantic_model

# Copy examples locally
python -m pydantic_ai_examples --copy-to examples/
```

### Available Examples
```bash
# Various examples
python -m pydantic_ai_examples.question_graph
python -m pydantic_ai_examples.flight_booking
python -m pydantic_ai_examples.stream_markdown
python -m pydantic_ai_examples.stream_whales
python -m pydantic_ai_examples.sql_gen
python -m pydantic_ai_examples.rag
python -m pydantic_ai_examples.ag_ui
```

## CLI Tool (clai)

### Installation and Usage
```bash
# Install and run with uvx
uvx clai

# Install globally with uv
uv tool install clai
clai

# Install globally with pip
pip install clai
clai

# Get help
uvx clai --help
```

## Development and Contributing

### Clone and Setup
```bash
git clone git@github.com:<your-username>/pydantic-ai.git
cd pydantic-ai
make install
```

### Development Commands
```bash
# Install dependencies
make install

# Run pre-commit checks
pre-commit run --all-files

# Run tests
make test

# Build and serve docs
make docs
make docs-serve

# Run specific tests
uv run pytest tests/test_agent.py::test_function_name -v
```

### Setup Requirements
- Python 3.10+
- uv version 0.4.30 or later
- pre-commit (install via `uv tool install pre-commit`)

## Environment Variables

Common environment variables used across examples and integrations:

- `OPENAI_API_KEY` - OpenAI API key
- `GEMINI_API_KEY` - Google Gemini API key  
- `ANTHROPIC_API_KEY` - Anthropic API key
- `TAVILY_API_KEY` - Tavily search API key
- `PYDANTIC_AI_MODEL` - Override default model for examples
- `ACI_API_KEY` - ACI.dev API key
- `LINKED_ACCOUNT_OWNER_ID` - For ACI.dev tool integration

## Key Features Summary

1. **Type Safety**: Full type safety with Pydantic models for inputs and outputs
2. **Model Agnostic**: Support for OpenAI, Anthropic, Google, Groq, Cohere, Mistral, and more
3. **Dependency Injection**: Type-safe dependency injection for database connections, APIs, etc.
4. **Structured Output**: Automatic validation and parsing of LLM responses
5. **Tool Integration**: Rich ecosystem of tools and third-party integrations
6. **Streaming Support**: Real-time streaming of responses and structured outputs
7. **Durable Execution**: Integration with Temporal for reliable, long-running workflows
8. **MCP Support**: Model Context Protocol for standardized tool communication
9. **Built-in Tools**: Web search, URL processing, and common utilities
10. **FastAPI-like DX**: Familiar development experience for Python developers

This documentation provides a comprehensive overview of Pydantic AI's capabilities, from basic usage to advanced features like durable execution and MCP integration.