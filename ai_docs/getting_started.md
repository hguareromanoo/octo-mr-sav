# Pydantic AI Getting Started Guide

## Quick Start

This guide will help you get up and running with Pydantic AI in minutes.

## 1. Installation

Install Pydantic AI with your preferred AI provider:

```bash
# For OpenAI
pip install "pydantic-ai-slim[openai]"

# For Anthropic
pip install "pydantic-ai-slim[anthropic]"

# For Google Gemini
pip install "pydantic-ai-slim[google]"
```

## 2. Set Up API Key

Choose your provider and set the corresponding environment variable:

```bash
# OpenAI
export OPENAI_API_KEY="sk-your-openai-api-key"

# Anthropic
export ANTHROPIC_API_KEY="your-anthropic-api-key"

# Google Gemini
export GOOGLE_API_KEY="your-google-api-key"
```

## 3. Your First Agent

Create a simple agent that can answer questions:

```python
from pydantic_ai import Agent

# Create an agent with basic instructions
agent = Agent(
    'openai:gpt-4o',  # or 'anthropic:claude-sonnet-4-0' or 'gemini-1.5-pro'
    instructions='Be helpful and concise.',
)

# Run the agent
result = agent.run_sync('What is the capital of France?')
print(result.output)
# Output: The capital of France is Paris.
```

## 4. Agent with Structured Output

Define a Pydantic model to get structured responses:

```python
from pydantic import BaseModel
from pydantic_ai import Agent

class CityInfo(BaseModel):
    name: str
    country: str
    population: int
    interesting_fact: str

agent = Agent(
    'openai:gpt-4o',
    output_type=CityInfo,
    instructions='Extract city information from the user query.',
)

result = agent.run_sync('Tell me about Tokyo')
print(result.output)
# Output: CityInfo(name='Tokyo', country='Japan', population=37400068, 
#                  interesting_fact='Tokyo is the most populous urban area in the world')
```

## 5. Agent with Tools

Add tools that your agent can use:

```python
from pydantic_ai import Agent, RunContext

agent = Agent('openai:gpt-4o')

@agent.tool
def get_weather(location: str) -> str:
    """Get the current weather for a location."""
    # In a real app, you'd call a weather API
    return f"The weather in {location} is sunny and 22°C"

@agent.tool
def calculate(expression: str) -> float:
    """Calculate a mathematical expression."""
    # Be careful with eval in production!
    return eval(expression)

result = agent.run_sync('What is the weather in London and what is 15 * 7?')
print(result.output)
# The agent will call both tools and provide a comprehensive answer
```

## 6. Agent with Dependencies

Use dependency injection for database connections, API clients, etc:

```python
from dataclasses import dataclass
from pydantic_ai import Agent, RunContext

@dataclass
class DatabaseDeps:
    user_id: int
    api_key: str

agent = Agent(
    'openai:gpt-4o',
    deps_type=DatabaseDeps,
)

@agent.tool
async def get_user_data(ctx: RunContext[DatabaseDeps]) -> dict:
    """Fetch user data from database."""
    user_id = ctx.deps.user_id
    # Use ctx.deps.api_key for authentication
    return {"name": "John Doe", "email": "john@example.com"}

# Run with dependencies
deps = DatabaseDeps(user_id=123, api_key="secret")
result = agent.run_sync('Get my user information', deps=deps)
```

## 7. Streaming Responses

Stream responses for real-time interaction:

```python
import asyncio
from pydantic_ai import Agent

agent = Agent('openai:gpt-4o')

async def stream_example():
    async with agent.run_stream('Write a short story about a robot') as response:
        async for text in response.stream_text():
            print(text, end='', flush=True)
    print()  # New line at the end

# Run the streaming example
asyncio.run(stream_example())
```

## 8. Multiple Interaction Methods

Pydantic AI supports both sync and async patterns:

```python
from pydantic_ai import Agent

agent = Agent('openai:gpt-4o')

# Synchronous (blocking)
result = agent.run_sync('Hello!')
print(result.output)

# Asynchronous (non-blocking)
async def async_example():
    result = await agent.run('Hello!')
    print(result.output)

# Streaming
async def stream_example():
    async with agent.run_stream('Tell me a joke') as response:
        async for text in response.stream_text():
            print(text, end='')
```

## 9. Error Handling and Retries

Handle common scenarios with built-in retry mechanisms:

```python
from pydantic_ai import Agent, ModelRetry

agent = Agent('openai:gpt-4o')

@agent.tool
def risky_operation(value: int) -> str:
    """An operation that might fail."""
    if value < 0:
        raise ModelRetry("Value must be positive. Please try again with a positive number.")
    return f"Success! Result: {value * 2}"

result = agent.run_sync('Calculate something with -5')
# The agent will retry with a positive number
```

## 10. Dynamic Instructions

Create context-aware instructions:

```python
from datetime import datetime
from pydantic_ai import Agent, RunContext

agent = Agent(
    'openai:gpt-4o',
    deps_type=str,  # User's name
)

@agent.instructions
def dynamic_instructions(ctx: RunContext[str]) -> str:
    user_name = ctx.deps
    current_time = datetime.now().strftime("%H:%M")
    return f"You are helping {user_name}. The current time is {current_time}. Be personalized and helpful."

result = agent.run_sync('What should I do now?', deps='Alice')
```

## Common Patterns

### 1. Question-Answer Bot

```python
from pydantic_ai import Agent

qa_agent = Agent(
    'anthropic:claude-sonnet-4-0',
    instructions='''
    You are a helpful Q&A assistant. 
    - Provide accurate, concise answers
    - If you're unsure, say so
    - Ask for clarification when needed
    ''',
)

result = qa_agent.run_sync('How do neural networks learn?')
```

### 2. Data Processor

```python
from pydantic import BaseModel
from pydantic_ai import Agent

class ProcessedData(BaseModel):
    summary: str
    key_points: list[str]
    action_items: list[str]

processor = Agent(
    'openai:gpt-4o',
    output_type=ProcessedData,
    instructions='Analyze the input and extract key information.',
)
```

### 3. Customer Support Agent

```python
from pydantic_ai import Agent

support_agent = Agent(
    'anthropic:claude-sonnet-4-0',
    instructions='''
    You are a customer support representative.
    - Be empathetic and helpful
    - Ask clarifying questions
    - Provide step-by-step solutions
    - Escalate complex issues when appropriate
    ''',
)

@support_agent.tool
def check_order_status(order_id: str) -> str:
    """Check the status of an order."""
    # Mock implementation
    return f"Order {order_id} is in transit, expected delivery: 2 days"
```

## Next Steps

Now that you have the basics:

1. **Read the Documentation**: Explore detailed guides for [tools](tools.md), [models](models.md), and [advanced features](advanced.md)

2. **Try Examples**: Run the included examples:
   ```bash
   pip install "pydantic-ai[examples]"
   python -m pydantic_ai_examples.pydantic_model
   ```

3. **Join the Community**: 
   - GitHub: [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai)
   - Discord: [Pydantic Discord](https://discord.gg/pydantic)

4. **Build Something**: Start with a simple use case and gradually add complexity

## Tips for Success

- **Start Simple**: Begin with basic agents and add features incrementally
- **Use Type Hints**: Leverage Pydantic's type safety for robust applications
- **Handle Errors**: Implement proper error handling and retry logic
- **Test Thoroughly**: Test your agents with various inputs and edge cases
- **Monitor Usage**: Keep track of API usage and costs
- **Version Control**: Use clear versioning for your agent definitions

## Common Issues

### API Key Not Found
```python
# Make sure your environment variable is set
import os
print(os.getenv('OPENAI_API_KEY'))  # Should not be None
```

### Model Not Available
```python
# Check if your chosen model is available
from pydantic_ai import Agent

try:
    agent = Agent('openai:gpt-4o')
    result = agent.run_sync('Hello')
except Exception as e:
    print(f"Error: {e}")
```

### Rate Limiting
```python
# Use built-in retry mechanisms
from pydantic_ai import Agent
from pydantic_ai.settings import ModelSettings

agent = Agent(
    'openai:gpt-4o',
    settings=ModelSettings(
        max_retries=3,
        retry_delay=1.0,
    )
)
```

You're now ready to build powerful AI applications with Pydantic AI!