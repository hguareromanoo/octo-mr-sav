"""
Graph State Schemas for the Multi-Agent Sales System

This module defines the core state schema that flows through all agents in the 
LangGraph-based sales conversation system. Follows LangGraph best practices for 
state design with proper type annotations and message handling.
"""

from typing import Annotated, List, Optional, Dict, Any
from typing_extensions import TypedDict
from datetime import datetime
from enum import Enum
from uuid import UUID
from pydantic import BaseModel, Field
from pydantic_ai.messages import ModelMessage, ModelRequest, UserPromptPart
import sys
import os
import json
# =============================================================================
# ENUMS AND CONSTANTS
# =============================================================================

class SPINStage(str, Enum):
    """SPIN Selling methodology stages"""
    SITUATION = "situation"
    PROBLEM = "problem" 
    IMPLICATION = "implication"
    NEED_PAYOFF = "need_payoff"

class PersonaType(str, Enum):
    """Customer persona types based on MR Digital's mapped profiles
    The personas are referenced at business_context/personas.md
    Each one is detailed at business_context/personas/<persona>.md
    """

    INICIADO_DIGITAL = "001_iniciado_digital"
    ESPECIALISTA_ANALOGICO = "002_especialista_analogico" 
    RECEM_ESPECIALIZADO = "003_recem_especializado"
    FOCADO_EM_PROTESE = "004_protesista"
    INDETERMINADO = "indeterminado"

class LeadStage(str, Enum):
    """Overall lead stage in the sales funnel"""
    FIRST_CONTACT = "first_contact"
    QUALIFICATION = "qualification"
    QUALIFIED = "qualified"
    VERBAL_COMMITMENT = "verbal_commitment"
    STUDENT_ENROLLED = "student_enrolled"
    




# =============================================================================
# PYDANTIC MODELS (for complex nested data)
# =============================================================================

class ExtractedEntities(BaseModel):
    """
    FOCUSED output for the Entity Extraction Agent.
    Maps directly to the expected JSON structure for extracted entities.
    """
    # Professional Context
    especialidade: Optional[str] = Field(None, description="Área de atuação declarada ou inferida (Ex: 'implantodontista', 'protesista')")
    experiencia: Optional[str] = Field(None, description="Nível de experiência declarado ou inferido (Ex: 'recém-formado', '+10 anos', 'décadas de experiência')")
    
    # Core Extracted Entities
    dores_verbalizadas: List[str] = Field(default_factory=list, description="Problemas, frustrações ou dificuldades explícitas")
    desejos_expressos: List[str] = Field(default_factory=list, description="Objetivos, metas ou o que o lead busca alcançar")
    hardware_software: List[str] = Field(default_factory=list, description="Equipamentos ou programas mencionados")
    termos_tecnicos: List[str] = Field(default_factory=list, description="Jargões e termos específicos da área")
    context_markers: List[str] = Field(default_factory=list, description="Informações contextuais relevantes que não se encaixam nas outras categorias")
    course_interest: Optional[str] = Field(None, description="Curso ou programa de interesse declarado")
    # Extraction Metadata
    extraction_timestamp: datetime = Field(default_factory=datetime.now)


class PersonaAssessment(BaseModel):
    """
    Persona classification and matching results.
    Separate from entity extraction for focused agent responsibilities.
    """
    matched_persona: PersonaType = Field(PersonaType.INDETERMINADO, description="Best matching customer persona")
    persona_confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence in persona match")
    persona_reasoning: str = Field("", description="Reasoning behind persona classification")
    persona_indicators: List[str] = Field(default_factory=list, description="Key indicators that led to this persona")
    assessment_timestamp: datetime = Field(default_factory=datetime.now)


class ConversationProfile(BaseModel):
    """
    High-level conversation and customer profile.
    Aggregates insights from multiple agents.
    """
    # Lead Qualification
    lead_stage: LeadStage = Field(LeadStage.FIRST_CONTACT, description="Current stage in sales funnel")
    qualification_score: float = Field(0.0, ge=0.0, le=1.0, description="How qualified this lead is")
    
    # Conversation State
    engagement_level: float = Field(0.0, ge=0.0, le=1.0, description="Customer engagement level")
    
    # Profile Completeness
    profile_completeness: float = Field(0.0, ge=0.0, le=1.0, description="How complete our understanding is")
    
    # Timestamps
    last_updated: datetime = Field(default_factory=datetime.now)


class StrategicPlan(BaseModel):
    """Tactical Agent's strategic plan for the conversation"""
    # SPIN Methodology
    current_spin_stage: SPINStage = Field(description="Current SPIN stage")
    next_question_focus: str = Field(description="Focus area for next question")
    spin_insights: List[str] = Field(default_factory=list, description="Strategic insights")
    created_at: datetime = Field(default_factory=datetime.now)

class NodeInfo(BaseModel):
    """Information about a node retrieved from the graph"""
    id: str = Field(description="Node ID")
    labels: List[str] = Field(description="Node labels")
    properties: Dict[str, Any] = Field(description="Node properties")
    relevance_score: float = Field(0.0, description="Relevance score from traversal")

class KnowledgeContext(BaseModel):
    """Context retrieved from knowledge graph for current conversation"""
    retrieved_nodes: Optional[List[NodeInfo]] = Field(default_factory=list, description="Nodes retrieved from knowledge graph")
    course_information: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Relevant course details")
    technical_content: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Technical dental information")
    persona_scripts: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Persona-specific conversation scripts")
    last_retrieval: datetime = Field(default_factory=datetime.now)


class ResponseMetadata(BaseModel):
    """Metadata about the generated response"""
    response_type: str = Field(description="Type of response (question, information, objection_handling, etc.)")
    persona_tone: Optional[str] = Field(None, description="Tone adapted for persona")
    guardrails_passed: bool = Field(True, description="Whether response passed guardrails validation")
    generation_timestamp: datetime = Field(default_factory=datetime.now)


# =============================================================================
# MAIN GRAPH STATE
# =============================================================================


class ConvState(TypedDict):
    """
    Main state schema for the multi-agent sales conversation system.
    
    Follows LangGraph best practices:
    - Uses TypedDict for the main state container
    - Uses Annotated types for special handling (like message lists)
    - Keeps state minimal and focused on what flows between agents
    - Uses Pydantic models for complex nested data structures
    - Separates concerns: entities, persona, conversation profile
    """
    
    # Core Identifiers
    user_id: str  # WhatsApp user ID or unique conversation identifier
    thread_id: str  # Conversation thread ID for persistence
    
    # Message Handling (using LangGraph's add_messages reducer)
    messages: Annotated[List[str], lambda x, y: x + y]  # List of message strings
    
    # Agent State Components (separated by responsibility)
    extracted_entities: ExtractedEntities  # Output from Entity Extraction Agent
    persona_assessment: Optional[PersonaAssessment]  # Output from Persona Classification Agent  
    conversation_profile: ConversationProfile  # High-level profile and qualification
    strategic_plan: Optional[StrategicPlan]  # Created by Tactical Agent
    knowledge_context: Optional[KnowledgeContext]  # Populated by Entity-Node Mapping Agent
    

    # Flow Control
    current_agent: str  # Which agent should process next
    processing_stage: str  # Current processing stage
    
    # Error Handling
    error_count: int  # Number of errors encountered
    last_error: Optional[str]  # Last error message
    
    # Session Metadata
    conversation_started: datetime
    last_activity: datetime
    
    # Analytics & Learning
    conversation_metrics: Dict[str, Any]  # For analytics and continuous learning
# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def create_initial_state(user_id: str, thread_id: str, initial_message: str) -> ConvState:
    """Create initial conversation state with separated concerns"""
    now = datetime.now()
    
    return ConvState(
        user_id=user_id,
        thread_id=thread_id,
        messages=[initial_message],  # Store the raw message string for now
        extracted_entities=ExtractedEntities(),
        persona_assessment=None,
        conversation_profile=ConversationProfile(),
        strategic_plan=None,
        knowledge_context=None,
        response_metadata=None,
        current_agent="entity_extraction",
        processing_stage="initial",
        error_count=0,
        last_error=None,
        conversation_started=now,
        last_activity=now,
        conversation_metrics={}
    )


def update_activity_timestamp(state: ConvState) -> ConvState:
    """Update the last activity timestamp"""
    state["last_activity"] = datetime.now()
    return state

# =============================================================================
# VALIDATION HELPERS
# =============================================================================

def validate_state_integrity(state: ConvState) -> bool:
    """Validate that the state is in a consistent state"""
    try:
        # Check required fields
        assert state["user_id"], "user_id is required"
        assert state["thread_id"], "thread_id is required"
        assert state["messages"], "messages list cannot be empty"
        assert isinstance(state["extracted_entities"], ExtractedEntities), "extracted_entities must be ExtractedEntities instance"
        assert isinstance(state["conversation_profile"], ConversationProfile), "conversation_profile must be ConversationProfile instance"
        
        # Check timestamp consistency
        assert state["conversation_started"] <= state["last_activity"], "Invalid timestamp order"
        
        return True
    except (AssertionError, KeyError, TypeError):
        return False


# =============================================================================
# STATE TRANSITIONS
# =============================================================================

def transition_to_agent(state: ConvState, next_agent: str, stage: str) -> ConvState:
    """Safely transition to the next agent"""
    state["current_agent"] = next_agent
    state["processing_stage"] = stage
    state["last_activity"] = datetime.now()
    return state


def increment_error_count(state: ConvState, error_message: str) -> ConvState:
    """Track errors in the conversation flow"""
    state["error_count"] += 1
    state["last_error"] = error_message
    state["last_activity"] = datetime.now()
    return state


# =============================================================================
# PYDANTIC AI DEPENDENCIES
# =============================================================================

class PydanticAIDeps(BaseModel):
    """
    Dependency class for PydanticAI agents.

    Contains all external dependencies needed by the agents:
    - Neo4jGraphExplorer for knowledge graph traversal
    - ConvState for conversation state access
    """
    neo4j_explorer: Any = Field(description="Neo4j graph explorer instance")
    conv_state: ConvState = Field(description="Current conversation state")

    class Config:
        arbitrary_types_allowed = True


# =============================================================================
# AGENT-SPECIFIC HELPERS
# =============================================================================
