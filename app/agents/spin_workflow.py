from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelMessagesTypeAdapter, ModelMessage
from datetime import datetime
from typing import List
from app.models.graph_schemas import *
from app.agents.prompts import get_spin_prompt, get_octo_few_shot
from app.services.graph_entity_mapping import Neo4jHybridSearch
import asyncio
from typing import Literal
import os
import json
from dotenv import load_dotenv
load_dotenv() 
 
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def convert_message_to_pydantic_json(message: str) -> str:
    """
    Convert a string message to proper JSON format expected by ModelMessagesTypeAdapter.

    Based on pydantic-ai UserPromptPart format, text parts should have:
    - kind: 'request' for ModelRequest
    - parts: list containing UserPromptPart objects with correct part_kind
    """
    message_request = {
        "kind": "request",
        "parts": [{
            "part_kind": "user-prompt",
            "content": message
        }]
    }
    # Return as JSON array (list) as expected by ModelMessagesTypeAdapter
    return json.dumps([message_request])

def prepare_message_history(messages: List[str]) -> List[ModelMessage]:
    """
    Convert a list of string messages to proper ModelMessage format for pydantic-ai agents.
    
    Args:
        messages: List of string messages from ConvState
        
    Returns:
        List of ModelMessage objects ready for pydantic-ai
    """
    message_history: List[ModelMessage] = []
    
    for raw_msg in messages:
        try:
            if isinstance(raw_msg, str):
                # Convert string to proper JSON format
                json_msg = convert_message_to_pydantic_json(raw_msg)
                validated_msgs = ModelMessagesTypeAdapter.validate_json(json_msg)
                if isinstance(validated_msgs, list):
                    message_history.extend(validated_msgs)
                else:
                    message_history.append(validated_msgs)
            else:
                # Assume it's already in proper JSON format
                validated_msgs = ModelMessagesTypeAdapter.validate_json(raw_msg)
                if isinstance(validated_msgs, list):
                    message_history.extend(validated_msgs)
                else:
                    message_history.append(validated_msgs)
        except Exception as e:
            # Log error but continue with other messages
            print(f"Warning: Failed to parse message {raw_msg}: {e}")
            continue
    
    return message_history

# =============================================================================
# AGENT DEFINITION
# =============================================================================

entity_extractor = Agent(
        model='openai:gpt-4o-mini',  # High-accuracy model for complex extraction
        output_type=ExtractedEntities)  # Updated to use focused ExtractedEntities

tactical_agent = Agent(
        model='openai:gpt-4o',  # High-accuracy model for complex
        deps_type=PydanticAIDeps,
        output_type=StrategicPlan) 

persona_matcher = Agent(
        model='openai:gpt-4o-mini',
        output_type=PersonaAssessment)

octo_agent = Agent(
        model='openai:gpt-4o-mini',
        output_type=str)
# =============================================================================

def _format_list(items):
    if not items:
        return "*Nenhum identificado ainda*"
    return "\n".join(f"- {item}" for item in items if item)

def _format_knowledge_context_markdown(knowledge_context: Optional[KnowledgeContext]) -> str:
    """
    Formats the knowledge context retrieved from the graph into a readable markdown format
    for the tactical agent to understand the available context.
    """
    if not knowledge_context or not knowledge_context.retrieved_nodes:
        return "*Nenhum contexto do grafo ainda mapeado.*"
    
    formatted_context = "## 🧠 **Contexto Recuperado do Grafo de Conhecimento**\n\n"
    
    # Group nodes by label for better organization
    nodes_by_label = {}
    for node in knowledge_context.retrieved_nodes:
        for label in node.labels:
            if label not in nodes_by_label:
                nodes_by_label[label] = []
            nodes_by_label[label].append(node)
    
    # Format each label group
    for label, nodes in nodes_by_label.items():
        # Add emoji mapping for different node types
        emoji_map = {
            "Persona": "👤", "Dor": "😰", "Desejo": "🎯", 
            "Argumento_Valor": "💡", "Filosofia": "🧘", "Metodologia": "📋",
            "Hardware": "🔧", "Software": "💻"
        }
        emoji = emoji_map.get(label, "📝")
        
        formatted_context += f"### {emoji} **{label}** ({len(nodes)} nós)\n\n"
        
        for node in nodes:
            props = node.properties
            nome = props.get('nome', props.get('conceito', 'N/A'))
            descricao = props.get('descricao', props.get('descricao_valor', props.get('resumo', 'Sem descrição')))
            
            formatted_context += f"**{nome}** (Relevância: {node.relevance_score:.2f})\n"
            formatted_context += f"- {descricao}\n\n"
    
    return formatted_context

@entity_extractor.system_prompt
async def add_ext_context(ctx: RunContext[ConvState]) -> str:
    system_prompt = get_spin_prompt("entity_extraction")

    """
    Adds conversation context to the system prompt.
    
    Creates a structured template with:
    - Current conversation profile and lead stage
    - Previously extracted entities (highlighted)
    - Conversation history length and patterns
    """
    state = ctx.deps
    
    # Get current extracted entities (It is a Typed Dict)
    current_entities = state['extracted_entities']
    conversation_profile = state['conversation_profile']
    persona_assessment = state['persona_assessment']

    # Calculate conversation metrics
    # Build the context template
    system_prompt += f"""
# Conversation Information

**Lead Stage**: {conversation_profile.lead_stage.value}
**Qualification Score**: {conversation_profile.qualification_score:.2f}/1.0
**Profile Completeness**: {conversation_profile.profile_completeness:.2f}/1.0
**Engagement Level**: {conversation_profile.engagement_level:.2f}/1.0


## Current Extracted Entities

### 🎯 **Especialidade (Specialty)**
{f"**{current_entities.especialidade}**" if current_entities.especialidade else "*Não identificada ainda*"}

### 📊 **Experiência (Experience Level)**  
{f"**{current_entities.experiencia}**" if current_entities.experiencia else "*Não identificada ainda*"}

### 😰 **Dores Verbalizadas (Pain Points)**
{_format_list(current_entities.dores_verbalizadas)}

### 🎯 **Desejos Expressos (Desires)**
{_format_list(current_entities.desejos_expressos)}

### 🔧 **Hardware/Software Mencionados**
{_format_list(current_entities.hardware_software)}

### 🔬 **Termos Técnicos Identificados**
{_format_list(current_entities.termos_tecnicos)}

### 📝 **Context Markers**
{_format_list(current_entities.context_markers)}

"""
    return system_prompt


@tactical_agent.system_prompt
async def add_tactical_context(ctx: RunContext[PydanticAIDeps]) -> str:
    system_prompt = get_spin_prompt("strategic_planning")
    current_entities = ctx.deps.conv_state['extracted_entities']
    knowledge_context = ctx.deps.conv_state.get('knowledge_context')

    system_prompt += f"""
# Contexto Relevante:

## Entidades Mapeadas
### 🎯 **Especialidade (Specialty)**
{f"**{current_entities.especialidade}**" if current_entities.especialidade else "*Não identificada ainda*"}

### 📊 **Experiência (Experience Level)**  
{f"**{current_entities.experiencia}**" if current_entities.experiencia else "*Não identificada ainda*"}

### 😰 **Dores Verbalizadas (Pain Points)**
{_format_list(current_entities.dores_verbalizadas)}

### 🎯 **Desejos Expressos (Desires)**
{_format_list(current_entities.desejos_expressos)}

### 🔧 **Hardware/Software Mencionados**
{_format_list(current_entities.hardware_software)}

### 🔬 **Termos Técnicos Identificados**
{_format_list(current_entities.termos_tecnicos)}

### 📝 **Context Markers**
{_format_list(current_entities.context_markers)}

{_format_knowledge_context_markdown(knowledge_context)}
    
    """
    
    return system_prompt




@tactical_agent.tool
async def find_related_argumentos_valor(ctx: RunContext[PydanticAIDeps], limit: int) -> str:
    """
    A partir do contexto JÁ MAPEADO na conversa (Personas, Dores, etc.), navega pelo grafo
    para encontrar os Argumentos de Valor mais conectados e relevantes. Use esta ferramenta para
    descobrir qual o melhor argumento para usar em seguida.
    """
    state = ctx.deps.conv_state
    graph_explorer = ctx.deps.neo4j_explorer
    knowledge_context = state.get('knowledge_context')
    
    # Extract node IDs using the proper method for NodeInfo objects
    context_node_ids = []
    if knowledge_context and knowledge_context.retrieved_nodes:
        context_node_ids = [node.id for node in knowledge_context.retrieved_nodes]
    
    if not context_node_ids:
        return "Contexto do grafo ainda não estabelecido. Não é possível encontrar argumentos relacionados."

    nodes = await graph_explorer.traverse_and_score(
        context_node_ids=context_node_ids,
        target_labels=["Argumento_Valor"],
        limit=limit
    )
    await graph_explorer.close()

    # Use the standalone formatting function
    from app.tools.graph_traversal import _format_traversal_results
    return await _format_traversal_results(nodes, "Argumentos de Valor")



@tactical_agent.tool
async def find_related_dores_e_desejos(ctx: RunContext[PydanticAIDeps], limit: int) -> str:
    """
    A partir do contexto JÁ MAPEADO na conversa (especialmente a Persona), navega pelo grafo
    para encontrar as Dores e Desejos mais prováveis que o lead ainda não verbalizou.
    Use para antecipar as necessidades do lead e fazer perguntas mais inteligentes.
    """
    graph_explorer = ctx.deps.neo4j_explorer
    state = ctx.deps.conv_state
    knowledge_context = state.get('knowledge_context')
    
    # Extract node IDs using the proper method for NodeInfo objects
    context_node_ids = []
    if knowledge_context and knowledge_context.retrieved_nodes:
        context_node_ids = [node.id for node in knowledge_context.retrieved_nodes]

    if not context_node_ids:
        return "Contexto do grafo ainda não estabelecido. Não é possível encontrar dores ou desejos relacionados."

    nodes = await graph_explorer.traverse_and_score(
        context_node_ids=context_node_ids,
        target_labels=["Dor", "Desejo"],
        limit=limit
    )
    await graph_explorer.close()

    # Use the standalone formatting function
    from app.tools.graph_traversal import _format_traversal_results
    return await _format_traversal_results(nodes, "Dores e Desejos")


@tactical_agent.tool
async def get_spin_stage_techniques(ctx: RunContext[ConvState], stage: SPINStage) -> str:
    
    spin_technique = {
    "situation": f"""
        **Objetivo Técnico:** Coletar fatos e informações de fundo sobre o contexto atual do lead. Esta é a fase de diagnóstico neutro.
        **Psicologia do Comprador:** O lead está em um estado passivo. Perguntas de situação não geram engajamento ou necessidade, e em excesso, podem causar tédio ou impaciência.
        **Estratégia do Vendedor:** Seja cirúrgico e econômico. Faça apenas as perguntas essenciais para estabelecer o contexto da persona e poder fazer perguntas de problema de forma inteligente.
        
        # Exemplos de Diálogos Eficazes:
        
        **Exemplo 1: Identificando o "Especialista Analógico"**

        * **Histórico da Conversa:**
            * **Lead:** "Olá! Quero informações sobre a imersão em Implantodontia Digital."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "SITUATION",
                "next_question_focus": "Explorar a desconexão entre a vasta experiência clínica do lead e as limitações do seu fluxo de trabalho atual (analógico), focando na dependência de terceiros (laboratórios).",
                "spin_insights": [
                    "Persona 'Especialista Analógico' identificada.",
                    "O contexto está claro. O próximo objetivo é validar a dor provável: 'Dependência Crítica do Laboratório'.",
                    "A pergunta deve ser aberta para que o lead verbalize o problema."
                ]
            }}
            ```

        **Exemplo 2: Identificando o "Iniciado Digital"**

        * **Histórico da Conversa:**
            * **Vendedor:** "Olá, boa tarde! Claro. Para eu entender como podemos te ajudar: você já tem algum contato com o fluxo digital hoje?"
            * **Lead:** "Sim, eu até hoje comprei um escanner e um computador pra rodar o programa, acho que vai me ajudar."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "SITUATION",
                "next_question_focus": "Investigar a lacuna entre possuir o equipamento e conseguir extrair valor dele. O foco é a subutilização do ativo.",
                "spin_insights": [
                    "Persona 'Iniciado Digital' identificada pela posse do hardware.",
                    "O próximo objetivo é descobrir se ele enfrenta a dor do 'Ativo Imobilizado'.",
                    "A pergunta deve normalizar o desafio para encorajá-lo a admitir a dificuldade."
                ]
            }}
            ```

        **Exemplo 3: Identificando o "Focado em Prótese"**

        * **Histórico da Conversa:**
            * **Lead:** "Olá, vi o anúncio do curso. Vocês abordam planejamento reverso para protocolos?"
            * **Vendedor:** "Olá! Sim, o planejamento reverso é um dos pilares. Você atua mais na parte cirúrgica ou na protética?"
            * **Lead:** "Sou protesista. Faço a reabilitação."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "SITUATION",
                "next_question_focus": "Explorar os desafios que um protesista enfrenta ao depender do trabalho cirúrgico de outros dentistas.",
                "spin_insights": [
                    "Persona 'Focado em Prótese' identificada.",
                    "O próximo passo é validar a dor primária desta persona: a 'Herança Cirúrgica'.",
                    "A pergunta de Problema deve focar na frequência com que ele lida com implantes mal posicionados."
                ]
            }}
            ```
        """,

    "problem": """
        **Objetivo Técnico:** Fazer o lead identificar e verbalizar dificuldades, insatisfações ou problemas com sua situação atual. É aqui que as 'Necessidades Implícitas' são descobertas.
        **Psicologia do Comprador:** O lead começa a sentir um leve desconforto e a reconhecer que sua situação atual não é perfeita.
        **Estratégia do Vendedor:** Use o contexto da fase de Situação para fazer perguntas direcionadas sobre desafios. O objetivo é que o lead admita uma dificuldade que sua solução pode resolver.
        
        # Exemplos de Diálogos Eficazes:

        **Exemplo 1: Investigando a dor do "Recém-Especializado"**

        * **Histórico da Conversa:**
            * **Vendedor:** "E agora que está começando a atuar, você sente que te falta segurança na colocação de implantes?"
            * **Lead:** "Sim."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "PROBLEM",
                "next_question_focus": "Conectar a 'insegurança' admitida com consequências profissionais e financeiras concretas (ex: recusa de casos rentáveis).",
                "spin_insights": [
                    "O lead confirmou a dor da 'Insegurança Cirúrgica'.",
                    "O objetivo agora é amplificar essa dor, mostrando seu impacto real.",
                    "A pergunta de Implicação deve fazer o lead refletir sobre o custo de oportunidade dessa insegurança."
                ]
            }}
            ```

        **Exemplo 2: Expondo a dor do "Iniciado Digital"**

        * **Histórico da Conversa:**
            * **Vendedor:** "Muitos colegas nos contam que, no início, é um desafio integrar o scanner no dia a dia. Isso faz sentido para você?"
            * **Lead:** "Total. Sinto que não uso nem 10% do que o equipamento pode fazer."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "IMPLICATION",
                "next_question_focus": "Quantificar o custo de oportunidade do 'ativo imobilizado', focando no impacto financeiro e na frustração profissional.",
                "spin_insights": [
                    "O lead verbalizou a dor da subutilização.",
                    "O próximo objetivo é explorar as consequências dessa dor.",
                    "A pergunta de Implicação deve conectar a subutilização ao retorno sobre o investimento (ROI) negativo."
                ]
            }}
            ```

        **Exemplo 3: Validando a dor do "Focado em Prótese"**

        * **Histórico da Conversa:**
            * **Vendedor:** "...com que frequência você recebe casos que te forçam a fazer 'malabarismos' na prótese para compensar?"
            * **Lead:** "Nossa, nem me fale. Acontece mais do que eu gostaria."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "IMPLICATION",
                "next_question_focus": "Explorar as consequências diretas da 'herança cirúrgica' em termos de tempo perdido, estresse e qualidade do trabalho final.",
                "spin_insights": [
                    "O lead confirmou a frustração com implantes mal posicionados.",
                    "O próximo passo é fazer com que ele sinta o peso dessas consequências.",
                    "A pergunta de Implicação deve explorar o impacto disso na sua reputação e satisfação profissional."
                ]
            }}
            ```
        """,
    "implication":  """
        **Objetivo Técnico:** Pegar um problema já identificado e explorar suas consequências, efeitos e ramificações para aumentar a urgência.
        **Psicologia do Comprador:** O lead começa a sentir o peso real do problema. A necessidade implícita começa a se tornar mais séria e a justificar uma ação.
        **Estratégia do Vendedor:** Conecte o problema a consequências de negócio claras: TEMPO, DINHEIRO, ESTRESSE, RISCO ou REPUTAÇÃO.
       
       # Exemplos de Diálogos Eficazes:
       
       **Exemplo 1: Amplificando a dor do "Especialista Analógico" Sênior**

        * **Histórico da Conversa:**
            * **Lead:** "Meu protético de confiança está se aposentando." (Problema)
            * **Vendedor:** "Quando um tratamento não sai como planejado por falha de um laboratório novo, qual o impacto disso no seu tempo de cadeira e no seu nível de estresse?"
            * **Lead:** "É terrível, perco horas de cadeira e a confiança do paciente fica abalada."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Fazer o lead verbalizar o valor de ter autonomia e controle, conectando isso à paz de espírito e à qualidade do trabalho.",
                "spin_insights": [
                    "As implicações de tempo e estresse estão claras.",
                    "O próximo objetivo é guiar o lead para a solução, fazendo-o descrever o 'mundo ideal'.",
                    "A pergunta de Need-Payoff deve focar nos benefícios da autonomia, usando o argumento 'Autonomia e Controle Operacional'."
                ]
            }}
            ```

        **Exemplo 2: Conectando a insegurança do "Recém-Especializado" à perda de receita**

        * **Histórico da Conversa:**
            * **Vendedor:** "Essa insegurança já fez você recusar ou encaminhar casos mais complexos e rentáveis?"
            * **Lead:** "Sim, várias vezes. Pego só os 'feijão com arroz'."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Fazer o lead calcular o valor da confiança, visualizando o ganho financeiro e de reputação ao destravar seu potencial.",
                "spin_insights": [
                    "A dor foi ligada a uma consequência financeira clara.",
                    "O próximo objetivo é fazer o lead construir o valor da solução em sua mente.",
                    "A pergunta de Need-Payoff deve usar a metáfora do 'GPS para a Confiança' para que ele descreva os benefícios."
                ]
            }}
            ```

        **Exemplo 3: Explorando as consequências do 'Ativo Imobilizado' do "Iniciado Digital"**

        * **Histórico da Conversa:**
            * **Vendedor:** "Qual é o sentimento de ver esse equipamento de ponta subutilizado?"
            * **Lead:** "É exatamente isso. É frustrante."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Fazer o lead verbalizar o que significaria 'desbloquear' o valor do seu investimento, focando nos benefícios em produtividade e diferenciação.",
                "spin_insights": [
                    "A implicação emocional (frustração) foi estabelecida.",
                    "O objetivo agora é mudar o foco da dor para a solução.",
                    "A pergunta de Need-Payoff deve usar o argumento 'O Desbloqueio do Ativo Imobilizado' para que ele descreva o cenário ideal."
                ]
            }}
            ```
        """,
        
    "need_payoff":  """
        **Objetivo Técnico:** Fazer com que o próprio lead verbalize o valor, os benefícios e a utilidade de uma solução, transformando a 'Necessidade Implícita' em uma 'Necessidade Explícita'.
        **Psicologia do Comprador:** O humor muda de negativo para positivo. O lead passa a focar nas soluções e, ao descrever os benefícios, convence a si mesmo do valor.
        **Estratégia do Vendedor:** Faça perguntas positivas e construtivas que incentivem o lead a pensar em um futuro melhor.
        
        # Exemplos de Diálogos Eficazes:

        **Exemplo 1: Construindo o valor para o "Recém-Especializado"**

        * **Histórico da Conversa:**
            * **Vendedor:** "...se você tivesse a segurança de um GPS para a cirurgia, qual seria o valor disso para você começar a aceitar casos mais complexos com total confiança?"
            * **Lead:** "Nossa, seria tudo. Mudaria meu patamar profissional."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Apresentar a Imersão como a solução que entrega exatamente o benefício que ele acabou de descrever ('mudar de patamar').",
                "spin_insights": [
                    "O lead verbalizou a Necessidade Explícita.",
                    "O valor foi construído. O objetivo agora é conectar esse valor diretamente ao nosso produto.",
                    "A próxima mensagem não é uma pergunta, mas sim a apresentação da solução como a ponte para o resultado desejado."
                ]
            }}
            ```

        **Exemplo 2: Deixando o "Focado em Prótese" construir a solução**

        * **Histórico da Conversa:**
            * **Vendedor:** "...como mudaria sua vida profissional se você pudesse ser a arquiteta do caso do início ao fim?"
            * **Lead:** "Seria a realização de um sonho. Teria paz de espírito e entregaria um trabalho muito superior."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Conectar a 'realização do sonho' e a 'paz de espírito' à proposta de valor do curso de Aperfeiçoamento, que oferece o controle que ele deseja.",
                "spin_insights": [
                    "O lead usou palavras fortes ('sonho', 'paz de espírito'), indicando uma alta necessidade explícita.",
                    "O objetivo é solidificar essa conexão. A próxima etapa é apresentar o curso que materializa essa visão.",
                    "O argumento 'O Poder do Arquiteto da Reabilitação' deve ser usado na apresentação da solução."
                ]
            }}
            ```

        **Exemplo 3: O "Iniciado Digital" verbalizando o ROI**

        * **Histórico da Conversa:**
            * **Vendedor:** "...Que tipo de impacto isso teria na sua produtividade e na sua capacidade de oferecer tratamentos diferenciados?"
            * **Lead:** "Eu seria muito mais rápido e finalmente poderia mostrar aos meus pacientes que estou na vanguarda da tecnologia."
        * **Planejamento Estratégico para a Próxima Mensagem:**
            ```json
            {{
                "current_spin_stage": "NEED_PAYOFF",
                "next_question_focus": "Apresentar a Imersão como o caminho mais rápido para alcançar a velocidade e a imagem de 'vanguarda' que ele acabou de descrever.",
                "spin_insights": [
                    "O lead definiu o ROI em seus próprios termos: velocidade e marketing.",
                    "A Necessidade Explícita está clara. O próximo passo é mostrar como nosso produto entrega isso.",
                    "A apresentação do curso deve ser enquadrada como a solução para o problema do 'ativo imobilizado'."
                ]
            }}
            ```
        """
}


    return spin_technique[stage.value]

@octo_agent.system_prompt
async def add_octo_context(ctx: RunContext[ConvState]) -> str:
    """
    Add strategic planning and extracted entities context to the system prompt for Octo agent.
    
    This function enhances the base system prompt with:
    - Strategic plan from the tactical agent (SPIN methodology insights)
    - Extracted entities from the conversation (customer context)
    """
    try:
        system_prompt = get_spin_prompt("octo_response")
    except Exception as e:
        print(f"Error loading base prompt: {e}")
        system_prompt = "You are Octo, a helpful assistant."
    
    # Add Strategic Planning Context
    strategic_plan: Optional[StrategicPlan] = ctx.deps.get('strategic_plan')
    if strategic_plan:
        system_prompt += f"""

# Planejamento Estratégico da Conversa

## Metodologia SPIN Atual
- **Estágio SPIN Atual**: {strategic_plan.current_spin_stage.value.upper()}
- **Foco da Próxima Pergunta**: {strategic_plan.next_question_focus}

## Insights Estratégicos
{chr(10).join(f"- {insight}" for insight in strategic_plan.spin_insights)}

"""

    else:
        system_prompt += """

# Planejamento Estratégico da Conversa
*Plano estratégico ainda não definido pelo agente tático.*
"""
    
    # Add Extracted Entities Context
    extracted_entities: ExtractedEntities = ctx.deps.get('extracted_entities')
    if extracted_entities:
        system_prompt += f"""

# Contexto Extraído da Conversa

## Contexto Profissional
- **Especialidade**: {extracted_entities.especialidade or "*Não identificada*"}
- **Experiência**: {extracted_entities.experiencia or "*Não informada*"}

## Entidades Extraídas
### Dores Verbalizadas
{chr(10).join(f"- {dor}" for dor in extracted_entities.dores_verbalizadas) if extracted_entities.dores_verbalizadas else "- *Nenhuma dor identificada ainda*"}

### Desejos Expressos
{chr(10).join(f"- {desejo}" for desejo in extracted_entities.desejos_expressos) if extracted_entities.desejos_expressos else "- *Nenhum desejo identificado ainda*"}

### Hardware/Software Mencionados
{chr(10).join(f"- {hw_sw}" for hw_sw in extracted_entities.hardware_software) if extracted_entities.hardware_software else "- *Nenhum equipamento/programa mencionado*"}

### Termos Técnicos
{chr(10).join(f"- {termo}" for termo in extracted_entities.termos_tecnicos) if extracted_entities.termos_tecnicos else "- *Nenhum termo técnico identificado*"}

### Marcadores de Contexto
{chr(10).join(f"- {marker}" for marker in extracted_entities.context_markers) if extracted_entities.context_markers else "- *Nenhum marcador contextual identificado*"}

"""
    else:
        system_prompt += """

# Contexto Extraído da Conversa
*Entidades ainda não extraídas da conversa.*
"""
    stage = strategic_plan.current_spin_stage if isinstance(strategic_plan, StrategicPlan) else strategic_plan.get('current_spin_stage', SPINStage.SITUATION)
    few_shot = get_octo_few_shot(stage=stage.value)
    system_prompt += few_shot

    knowledge_context = ctx.deps.conv_state.get('knowledge_context')

    system_prompt += f""""
# Contexto do Grafo de Conhecimento
{_format_knowledge_context_markdown(knowledge_context)}
"""
    
    return system_prompt


#=============================================================================
# GRAPH NODES
#=============================================================================
async def extract_entities(state: ConvState):
    # Handle both string messages (for CLI testing) and JSON message format
    current_message = state['messages'][-1]

    # Use the proper conversion function instead of direct validation
    message_history = prepare_message_history(state['messages'])
    message_text = current_message

    result = await entity_extractor.run(message_text,
        message_history=message_history, deps=state
    )

    return {'extracted_entities': result.output}

async def map_entities_to_nodes(state: ConvState):
    search_engine = Neo4jHybridSearch(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    entity_to_labels_map = {
        "dores_verbalizadas": ["Dor"], "desejos_expressos": ["Desejo", "Argumento_Valor"],
        "hardware_software": ["Hardware", "Software"],
        "termos_tecnicos": ["Filosofia", "Metodologia", "Hardware", "Software"],
        "context_markers": ["Persona"], "especialidade": ["Persona"], "experiencia": ["Persona"]
    }
    all_found_nodes, search_tasks = [], []
    entities = state['extracted_entities']  # This is an ExtractedEntities Pydantic model
    
    # Create entity dictionary manually since we need to access the Pydantic model properly
    entity_dict = {
        "especialidade": entities.especialidade,
        "experiencia": entities.experiencia,
        "dores_verbalizadas": entities.dores_verbalizadas,
        "desejos_expressos": entities.desejos_expressos,
        "hardware_software": entities.hardware_software,
        "termos_tecnicos": entities.termos_tecnicos,
        "context_markers": entities.context_markers
    }
    
    for entity_type, query_list in entity_dict.items():
        if entity_type in entity_to_labels_map and query_list:
            labels = entity_to_labels_map[entity_type]
            queries = query_list if isinstance(query_list, list) else [query_list]
            for query in queries:
                if query: search_tasks.append(search_engine.hybrid_search(query, labels, limit=3))
    
    search_results = await asyncio.gather(*search_tasks)
    for node_list in search_results:
        for node in node_list:
            # Convert to NodeInfo schema
            node_info = NodeInfo(
                id=node['id'],
                labels=node['labels'],
                properties={k: v for k, v in node['properties'].items() if k != 'embedding'},
                relevance_score=0.8  # Default relevance score for entity mapping
            )
            # Avoid duplicates
            if not any(existing.id == node_info.id for existing in all_found_nodes):
                all_found_nodes.append(node_info)

    await search_engine.close()
    return {'knowledge_context': KnowledgeContext(retrieved_nodes=all_found_nodes)}

async def strategic_planning(state: ConvState):
    """Strategic planning using SPIN methodology with proper message handling"""
    message_history = prepare_message_history(state['messages'])
    
    # Create Neo4j explorer instance
    from app.tools.graph_traversal import Neo4jGraphExplorer
    neo4j_explorer = Neo4jGraphExplorer(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)

    # Create PydanticAI deps object
    deps = PydanticAIDeps(
        neo4j_explorer=neo4j_explorer,
        conv_state=state
    )

    result = await tactical_agent.run(
        state['messages'][-1],
        message_history=message_history,
        deps=deps
    )
    return {'strategic_plan': result.output}




async def write_response(state: ConvState):
    """Generate response using proper message handling"""
    message_history = prepare_message_history(state['messages'])
    
    result = await octo_agent.run(
        state['messages'][-1],
        message_history=message_history, 
        deps=state
    )
    
    return {'messages': [result.output]}


