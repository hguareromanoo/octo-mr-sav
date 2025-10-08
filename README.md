
# Octo: Multi-Agent Sales System for Dental Education

## Project Overview

MR Digital is a dental education company specializing in digital implantology with a manual and inefficient sales funnel:

```
Instagram → WhatsApp → PDF → Enrollment
```

**Current Problems:**

- Low conversion rates for premium courses (>R$60K)
- Complete dependence on human customer service
- Inability to scale consultative sales processes

**Opportunity:** The company has 4 well-mapped customer personas and a structured consultative sales methodology, but cannot apply this at scale.

## Business Context

Digital implantology is a methodology that enables greater precision and predictability than traditional methods.

- **Target Audience:** Specialist dentists seeking continuing education
- **Products:**
    - Imersão (3 days - R$1.25K)
    - Atualização (10 months - 20K)
    - Especialização (2 years - R$40K+)
- **Sales Process:** Consultative, medium-long cycle, rational + emotional decision-making
- **Competitive Advantage:** 4 mapped personas with specific pain points and solutions
## What We're Building

A **multi-agent system** that automates MR Digital's sales funnel using AI to:

1. **Automatically qualify leads** by identifying which of the 4 customer profiles they match
2. **Conduct personalized consultative sales** using profile-specific scripts
3. **Optimize conversions** especially for high-value products
4. **Intelligent analytics** - the most powerful asset: refine ICP, identify knowledge gaps, generate FAQs, and continuously improve the system

The system replicates human consultative sales expertise in an automated and scalable way.

## Knowledge Base Architecture

The system leverages multiple knowledge sources:

- **Playbook Graph:** Persona scripts, value propositions, and conversation flows
- **Course Data:** Detailed curriculum, pricing, and scheduling information
- **Technical Knowledge:** Dental implantology expertise and terminology
- **Analytics Data:** Historical conversation patterns and conversion insights

## System Architecture

```mermaid
graph TD
    %% Input Layer
    WA[WhatsApp API] --> IM[Incoming Message]
    IM --> GR1[Guardrails Agent]
    
    %% Entity Extraction Layer
    GR1 --> EE[Entity Extraction Agent]
    EE --> UP[User Profile Database]
    
    %% Knowledge Base
    KB[Knowledge Base]
    KB --> PB[Playbook Graph]
    KB --> CD[Course Data]
    KB --> PS[Persona Scripts]
    
    %% Entity Classification
    EE --> |Extract Entities| EC[Entity Classes]
    EC --> SP[Specialty]
    EC --> EX[Experience Level]
    EC --> PP[Pain Points]
    EC --> RF[Relevant Facts]
    EC --> DE[Desires]
    EC --> TT[Technical Terms]
    
    %% Entity-Node Mapping Layer
    EC --> ENM[Entity-Node Mapping Agent]
    ENM --> |Semantic Search + BM25| PB
    ENM --> PM[Persona Matching]
    ENM --> DC[Dynamic Context Retrieval]
    
    %% Tactical Planning Layer
    PM --> TA[Tactical Agent - SPIN]
    DC --> TA
    UP --> TA
    TA --> |retrieve_context| KB
    TA --> SP_OUT[Strategic Plan Output]
    
    %% Strategic Plan Components
    SP_OUT --> CS[Current SPIN Stage]
    SP_OUT --> NF[Next Question Focus]
    SP_OUT --> IN[Insights]
    
    %% Response Generation Layer
    SP_OUT --> WA_AGENT[Writer Agent]
    WA_AGENT --> |Connection/Rapport| CR[Connection Response]
    WA_AGENT --> |Bridge| BR[Bridge Statement]
    WA_AGENT --> |Hook Question| HQ[Hook Question]
    
    %% Final Output
    CR --> FR[Final Response]
    BR --> FR
    HQ --> FR
    FR --> GR2[Guardrails Check]
    GR2 --> |Send Response| WA
    
    %% Analytics & Learning Loop
    FR --> AL[Analytics Layer]
    AL --> DA[Dashboard Analytics]
    AL --> ICP[ICP Refinement]
    AL --> FAQ[FAQ Generation]
    AL --> KB
    
    %% SPIN Stages
    subgraph SPIN_STAGES [SPIN Methodology]
        S[Situation Questions]
        P[Problem Questions]
        I[Implication Questions]
        N[Need-Payoff Questions]
    end
    
    TA --> SPIN_STAGES
    
    %% Course Information
    subgraph COURSES [Course Offerings]
        IM_COURSE[Imersão]
        AT_COURSE[Atualização]
        ESP_COURSE[Especialização]
    end
    
    KB --> COURSES
    
    %% User Profile Evolution
    UP --> |Profile Evolution| UPE[User Profile Enhancement]
    UPE --> UP
    
    %% Error Handling
    GR1 --> |Violation| ERR[Error Response]
    GR2 --> |Violation| ERR
    ERR --> WA
    
    %% Styling
    classDef agent fill:#e1f5fe,stroke:#0277bd,stroke-width:2px
    classDef knowledge fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    classDef data fill:#e8f5e8,stroke:#2e7d32,stroke-width:2px
    classDef output fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    
    class EE,ENM,TA,WA_AGENT,GR1,GR2 agent
    class KB,PB,CD,PS knowledge
    class UP,EC,SP_OUT data
    class FR,DA,WA output
```

## Three-Pillar System Architecture

### 1. SPIN Sales Flow

**Objective:** Conduct the complete sales process using consultative methodology.

#### Multi-Agent Architecture

The SPIN sales flow is powered by a sophisticated multi-agent system that replicates human consultative sales expertise:

##### 1. Entity Extraction Agent

**Purpose:** Extract and build user profiles incrementally from conversations.

```python
class Entities:
    specialty: str
    experience_level: str
    pain_points: List[str]
    relevant_facts: List[str]
    desires: List[str]
    technical_terms: List[str]
```

**Process:**

- Analyzes incoming messages for dental terminology, experience indicators, and pain points
- Updates user profile database incrementally
- Identifies behavioral patterns and preferences

##### 2. Entity-Node Mapping Agent

**Purpose:** Map extracted entities to relevant nodes in the knowledge graph.

**Techniques:**

- **Semantic comparison** using embeddings
- **BM25** for keyword matching
- **LLM-powered persona matching**

**Process:**

1. **Persona Matching:** Determines which of the 4 personas the user most closely matches
2. **Dynamic Context Retrieval:** Fetches relevant nodes based on entity classes
    - `pain_point` → `PAIN_NODE` → contextual information for Tactical Agent
3. **Prompt Engineering:** Builds contextual prompts for downstream agents

##### 3. Tactical Agent (SPIN Methodology)

**Purpose:** Develop strategic conversation plans using the SPIN selling methodology.

```python
class StrategicPlan:
    current_stage: SPINStage  # Situation, Problem, Implication, Need-Payoff
    next_question_focus: str
    insights: List[str]
    confidence_score: float
```

**SPIN Stages:**

- **Situation:** Understanding the dentist's current practice and challenges
- **Problem:** Identifying specific pain points and limitations
- **Implication:** Exploring consequences of not addressing problems
- **Need-Payoff:** Demonstrating value and benefits of solutions

**Capabilities:**

- Identifies current SPIN stage based on conversation history
- Determines optimal next question focus
- Uses `retrieve_context()` tool for technical dental information
- Maintains strategic rationale throughout the conversation

##### 4. Writer Agent

**Purpose:** Generate human-like responses based on strategic plans.

**Response Structure:**

1. **Connection/Rapport:** Personal connection and empathy
2. **Bridge:** Transition between topics
3. **Hook Question:** Strategic question to advance the SPIN process

**Features:**

- Persona-specific tone and language
- Technical accuracy for dental terminology
- Emotional intelligence for relationship building

##### 5. Guardrails Agent

**Purpose:** Ensure responses comply with business rules and ethical guidelines.

**Validation Checks:**

- Pricing and course information accuracy
- Professional communication standards
- Compliance with dental industry regulations
- Unreal promises

##### **Components:**

- Multi-agent conversation management
- Dynamic persona adaptation
- Progressive profiling and qualification
- Automated objection handling
- Conversion optimization

### 2. Dashboard Analytics

**Objective:** Provide intuitive visualization of course metrics, sales performance, and audience insights.

**Features:**

- Real-time conversation analytics
- Lead qualification tracking
- Persona distribution analysis
- Conversion funnel optimization
- Revenue attribution and forecasting
- A/B testing for conversation strategies

### 3. RAG Course System

**Objective:** Provide accurate, detailed answers about course content and logistics.

**Capabilities:**

- Semantic search across course materials
- Multi-modal content retrieval (text, images, videos)
- Context-aware responses
- Course comparison and recommendation
- Scheduling and enrollment automation

## Technical Implementation

### Core Technologies
#### AI Agents
1. **Agent Framework**: PydanticAI for agent creation and tools creation
2. **Orchestration**: LangGraph
#### Infrastructure
1. **API**: FastAPI
2. **Webhooks**: WhatsApp Business API service
3. **Database**: postgres (supabase) for Relational, pgvector for VectorDB, Neo4j for graph.
4. **Workers and queueing**: Redis

### Design Patterns:
1. Testing Oriented Development
- Unit tests -> test EVERY change made
- pytest
- Observability and expert-as-a-judge to enhance LLM response
2. Async 
3. Modularity

## Continuous Learning Loop

The system implements a sophisticated learning mechanism:

1. **Conversation Analysis:** Every interaction is analyzed for patterns and insights
2. **ICP Refinement:** Customer profiles are continuously updated based on real data
3. **FAQ Generation:** Common questions automatically identified and answered
4. **Script Optimization:** A/B testing for different conversation approaches
5. **Knowledge Gap Identification:** Areas where the system needs improvement

## Success Metrics

- **Conversion Rate Improvement:** Target 30% increase in qualified lead conversion
- **Response Time:** <2 second average response time
- **Customer Satisfaction:** Maintain >4.5/5 rating for automated interactions
- **Scale Achievement:** Handle 10x current conversation volume
- **Revenue Impact:** Increase sales pipeline value by 200%

