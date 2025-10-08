# Plan: Decoder Agent (Entity Extraction Agent)

## Problem Statement

The **Decoder Agent** is the first critical component in the multi-agent SPIN sales system for MR Digital's dental education platform. It serves as the **Entity Extraction Agent** responsible for analyzing incoming WhatsApp messages and conversation history to extract and structure key customer information that will drive personalized consultative sales interactions.

### Core Challenge
- **Input**: Unstructured conversational text from dental professionals via WhatsApp
- **Output**: Structured entities that enable persona matching and strategic conversation planning
- **Context**: Must work incrementally, building user profiles over multiple conversation turns

### Business Impact
Without accurate entity extraction, the downstream agents (Entity-Node Mapping, Tactical, Writer) cannot:
- Match customers to the correct persona (4 mapped customer profiles)
- Provide relevant technical dental information
- Execute effective SPIN sales methodology
- Optimize conversion rates for high-value courses (R$40K+)

## Technical Requirements

### Input/Output Data Structure
The Decoder Agent operates within the LangGraph state system using our unified schema defined in `app/models/graph_schemas.py`.

**Input**: `ConvState` - The complete conversation state containing:
- Message history via `messages: Annotated[List[BaseMessage], add_messages]`
- Current user profile via `user_profile: UserProfile`
- Conversation metadata (user_id, thread_id, timestamps)

**Output**: Updated `ConvState` with enhanced `UserProfile`

### Key Schema Components
```python
from app.models.graph_schemas import ConvState, UserProfile, PersonaType

# The UserProfile model that gets updated by the Decoder Agent
class UserProfile(BaseModel):
    # Professional Information
    specialty: Optional[str] = Field(None, description="Dental specialty")
    experience_level: Optional[str] = Field(None, description="Professional experience level")
    
    # Extracted Entities (core responsibility of Decoder Agent)
    pain_points: List[str] = Field(default_factory=list, description="Identified challenges")
    relevant_facts: List[str] = Field(default_factory=list, description="Important practice information")
    desires: List[str] = Field(default_factory=list, description="Goals and aspirations")
    technical_terms: List[str] = Field(default_factory=list, description="Dental terms used")
    

    matched_persona: Optional[PersonaType] = Field(None, description="Best matching customer persona")
    persona_confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence in persona match")
    
    # Profile Metadata
    profile_completeness: float = Field(0.0, ge=0.0, le=1.0, description="How complete the profile is")
    last_updated: datetime = Field(default_factory=datetime.now)

# Available PersonaTypes from our schema
class PersonaType(str, Enum):
    INICIADO_DIGITAL = "001_iniciado_digital"
    ESPECIALISTA_ANALOGICO = "002_especialista_analogico" 
    RECEM_ESPECIALIZADO = "003_recem_especializado"
    FOCADO_EM_PROTESE = "004_protesista"
    INDETERMINADO = "indeterminado"
```

## Architecture Design

## Architecture Design

### 1. Agent Configuration

```python
from pydantic_ai import Agent, RunContext
from app.models.graph_schemas import ConvState, UserProfile, PersonaType
# Define the agent using Pydantic AI

    entity_extractor = Agent(
        model='openai:gpt-4o',  # High-accuracy model for complex extraction
        output_type=UserProfile,
        system_prompt = 
        
         # Returns updated UserProfile
    )
    

# Decoder Agent as a LangGraph node function
async def decoder_agent_node(state: ConvState) -> ConvState:
    """
    Entity Extraction Agent node for LangGraph.
    
    Extracts entities from the current message and conversation history,
    updates the user profile incrementally, and performs persona matching.
    """
   
    # Create context for the agent
    current_message = state["messages"][-1].content if state["messages"] else ""
    conversation_history = [msg.content for msg in state["messages"]]
    
    # Run entity extraction
    updated_profile = await entity_extractor.run(
        f"Current message: {current_message}\n"
        f"Conversation history: {conversation_history}\n"
        f"Existing profile: {state['user_profile'].model_dump()}",
        deps=state  # Pass full state as dependencies
    )
    
    # Update state with new profile
    state["user_profile"] = updated_profile.data
    state["last_activity"] = datetime.now()
    
    # Transition to next agent
    state["current_agent"] = "entity_node_mapping"
    state["processing_stage"] = "entity_mapping"
    
    return state
```


### 2. Tools and State Integration

```python
@entity_extractor.tool
async def get_previous_profile(ctx: RunContext[ConvState]) -> str:
    """Retrieve the current user profile for incremental updates"""
    current_profile = ctx.deps["user_profile"]
    return f"""
    Current user profile:
    - Specialty: {current_profile.specialty}
    - Experience: {current_profile.experience_level}
    - Pain points: {current_profile.pain_points}
    - Desires: {current_profile.desires}
    - Technical terms: {current_profile.technical_terms}
    - Current persona: {current_profile.matched_persona}
    - Profile completeness: {current_profile.profile_completeness}
    
    Build upon this existing information. Only update fields with new/better information.
    """

```

## Testing Strategy

### 1. Unit Tests

```python
from app.models.graph_schemas import ConvState, UserProfile, PersonaType, create_initial_state
from langchain_core.messages import HumanMessage

def test_entity_extraction_basic():
    """Test basic entity extraction from simple message"""
    # Create initial state
    initial_message = HumanMessage(content="Hi, I'm Dr. Silva, an orthodontist with 5 years of experience. I'm struggling with complex cases and want to learn about digital workflows.")
    
    state = create_initial_state(
        user_id="test_user_123",
        thread_id="test_thread_456", 
        initial_message=initial_message
    )
    
    # Run decoder agent
    updated_state = await decoder_agent_node(state)
    
    # Verify profile updates
    profile = updated_state["user_profile"]
    assert profile.specialty == "Orthodontics"
    assert profile.experience_level in ["Intermediate", "5 years"]
    assert "complex cases" in profile.pain_points
    assert "digital workflows" in profile.desires
    assert "orthodontist" in profile.technical_terms
    assert profile.matched_persona != PersonaType.INDETERMINADO

def test_incremental_profile_building():
    """Test building entities over multiple conversation turns"""
    # Start with initial state
    msg1 = HumanMessage(content="I'm interested in implant courses")
    state = create_initial_state("user1", "thread1", msg1)
    
    # First extraction
    state = await decoder_agent_node(state)
    profile_v1 = state["user_profile"]
    
    # Add second message
    msg2 = HumanMessage(content="I've been practicing for 10 years but struggle with digital planning")
    state["messages"].append(msg2)
    
    # Second extraction should build on first
    state = await decoder_agent_node(state)
    profile_v2 = state["user_profile"]
    
    # Verify incremental updates
    assert len(profile_v2.pain_points) >= len(profile_v1.pain_points)
    assert profile_v2.experience_level is not None
    assert "digital planning" in profile_v2.pain_points

def test_persona_classification():
    """Test persona classification based on extracted entities"""
    profile = UserProfile(
        specialty="Implantology",
        experience_level="Beginner", 
        pain_points=["learning digital techniques"],
        desires=["modern implant workflows"]
    )
    
    persona, confidence = classify_persona(profile)
    assert persona == PersonaType.INICIADO_DIGITAL
    assert confidence > 0.7
```

### 2. Integration Tests

```python
def test_langgraph_state_flow():
    """Test agent integration within LangGraph state flow"""
    # Create mock conversation state
    initial_state = create_initial_state(
        "test_user", "test_thread",
        HumanMessage(content="I'm interested in learning implantology")
    )
    
    # Test state transitions
    updated_state = await decoder_agent_node(initial_state)
    
    # Verify state structure integrity
    assert validate_state_integrity(updated_state)
    assert updated_state["current_agent"] == "entity_node_mapping"
    assert updated_state["processing_stage"] == "entity_mapping"
    assert updated_state["user_profile"].profile_completeness > 0

def test_state_persistence():
    """Test state persistence across multiple agent calls"""
    # Test conversation memory and profile evolution
    pass
```

### 3. Performance Tests

```python
def test_response_time():
    """Ensure agent responds within 2 seconds"""
    # Test extraction speed with various message lengths
    
def test_concurrent_processing():
    """Test processing multiple conversations simultaneously"""
    # Test thread safety and resource usage
    
def test_memory_efficiency():
    """Ensure reasonable memory usage for long conversations"""
    # Test with conversation histories of 50+ messages
```

### 4. Quality Assurance Tests

```python
def test_persona_accuracy():
    """Test accuracy of persona classification"""
    test_cases = [
        ("Digital beginner", PersonaType.INICIADO_DIGITAL),
        ("Traditional expert", PersonaType.ESPECIALISTA_ANALOGICO),
        ("Recent specialist", PersonaType.RECEM_ESPECIALIZADO),
        ("Prosthetics focused", PersonaType.FOCADO_EM_PROTESE)
    ]
    
def test_dental_terminology_extraction():
    """Test extraction of dental-specific terms"""
    # Test technical term recognition and categorization
    
def test_experience_level_classification():
    """Test accurate classification of experience levels"""
    # Test experience level inference from various indicators
```
