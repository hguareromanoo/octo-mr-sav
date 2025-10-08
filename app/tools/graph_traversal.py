# File: app/tools/graph_traversal_tools.py
import os
import asyncio
from typing import List, Dict, Any, Optional

from neo4j import AsyncGraphDatabase
from dotenv import load_dotenv
import sys
from pydantic import BaseModel, Field
from pydantic_ai import RunContext

# --- Configuração de Path e Imports ---
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Importa as definições de estado do seu projeto
from app.models.graph_schemas import ConvState, KnowledgeContext, NodeInfo

load_dotenv()

# --- Configuração de Conexão ---
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

# =============================================================================
# MOTOR DE TRAVESSIA DO GRAFO (sem alterações)
# =============================================================================
class Neo4jGraphExplorer:
    """Realiza travessias no grafo a partir de um conjunto de nós de contexto."""
    def __init__(self, uri, user, password):
        self._driver = AsyncGraphDatabase.driver(uri, auth=(user, password))

    async def close(self):
        await self._driver.close()

    async def traverse_and_score(
        self,
        context_node_ids: List[str],
        target_labels: Optional[List[str]] = None,
        max_depth: int = 2,
        limit: int = 5
    ) -> List[NodeInfo]:
        if not context_node_ids: return []
        cypher_query = f"""
        MATCH (start_node) WHERE elementId(start_node) IN $context_node_ids
        MATCH path = (start_node)-[*1..{max_depth}]->(found_node)
        WHERE ($target_labels IS NULL OR size($target_labels) = 0 OR any(label IN labels(found_node) WHERE label IN $target_labels))
          AND NOT elementId(found_node) IN $context_node_ids
        WITH found_node, relationships(path) as rels
        WITH found_node,
             reduce(total_score = 0.0, r IN rels | total_score + coalesce(r.confidence_score, 5.0)) / size(rels) AS avg_confidence,
             1.0 / size(rels) AS distance_score,
             reduce(bonus = 0.0, r IN rels | bonus + CASE type(r) WHEN 'ABORDADO_POR' THEN 2.0 ELSE 0.0 END) as strategic_bonus
        WITH found_node, ((avg_confidence * 0.6) + (distance_score * 0.4) + strategic_bonus) AS relevance_score
        RETURN DISTINCT found_node, relevance_score
        ORDER BY relevance_score DESC
        LIMIT $limit
        """
        params = {"context_node_ids": context_node_ids, "target_labels": target_labels, "limit": limit}
        async with self._driver.session(database=NEO4J_DATABASE) as session:
            result = await session.run(cypher_query, **params)
            nodes = []
            async for record in result:
                node_data = record["found_node"]
                node_info = NodeInfo(
                    id=node_data.element_id,
                    labels=list(node_data.labels),
                    properties=dict(node_data.items()),
                    relevance_score=record["relevance_score"]
                )
                nodes.append(node_info)
            return nodes

# =============================================================================
# SCHEMAS DE INPUT E TOOLS DE TRAVESSIA INTEGRADAS
# =============================================================================


def _extract_node_ids_from_context(kc: Optional[KnowledgeContext]) -> List[str]:
    """Função helper para extrair com segurança os IDs dos nós do estado."""
    if not kc or not kc.retrieved_nodes:
        return []
    
    return [node.id for node in kc.retrieved_nodes]

async def _format_traversal_results(nodes: List[NodeInfo], title: str) -> str:
    if not nodes:
        return f"Nenhuma conexão relevante encontrada para '{title}' a partir do contexto atual."
    
    formatted_string = f"A partir do contexto atual, foram encontrados os seguintes '{title}' relevantes:\n\n"
    for i, node_info in enumerate(nodes):
        props = node_info.properties
        nome = props.get('nome', 'N/A')
        descricao = props.get('descricao', props.get('descricao_valor', 'Sem descrição.'))
        
        formatted_string += f"{i+1}. **Nome:** {nome} (Score de Relevância: {node_info.relevance_score:.2f})\n"
        formatted_string += f"   - **Descrição:** {descricao}\n\n"
        
    return formatted_string

# --- Ferramentas para o Agente Tático ---
# Supondo que seu agente se chama `tactical_agent`
# from app.agents.definitions import tactical_agent

#@tactical_agent.tool  <- DESCOMENTE QUANDO INTEGRAR NO ARQUIVO DO AGENTE
async def find_related_argumentos_valor(ctx: RunContext[ConvState], limit: int) -> str:
    """
    A partir do contexto JÁ MAPEADO na conversa (Personas, Dores, etc.), navega pelo grafo
    para encontrar os Argumentos de Valor mais conectados e relevantes. Use esta ferramenta para 
    descobrir qual o melhor argumento para usar em seguida.
    """
    state = ctx.deps
    knowledge_context = state.get('knowledge_context')
    context_node_ids = _extract_node_ids_from_context(knowledge_context)
    
    if not context_node_ids:
        return "Contexto do grafo ainda não estabelecido. Não é possível encontrar argumentos relacionados."

    explorer = Neo4jGraphExplorer(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    nodes = await explorer.traverse_and_score(
        context_node_ids=context_node_ids,
        target_labels=["Argumento_Valor"],
        limit=limit
    )
    await explorer.close()
    return await _format_traversal_results(nodes, "Argumentos de Valor")

async def find_related_dores_e_desejos(ctx: RunContext[ConvState], limit: int) -> str:
    """
    A partir do contexto JÁ MAPEADO na conversa (especialmente a Persona), navega pelo grafo 
    para encontrar as Dores e Desejos mais prováveis que o lead ainda não verbalizou. 
    Use para antecipar as necessidades do lead e fazer perguntas mais inteligentes.
    """
    state = ctx.deps
    knowledge_context = state.get('knowledge_context')
    context_node_ids = _extract_node_ids_from_context(knowledge_context)

    if not context_node_ids:
        return "Contexto do grafo ainda não estabelecido. Não é possível encontrar dores ou desejos relacionados."
        
    explorer = Neo4jGraphExplorer(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    nodes = await explorer.traverse_and_score(
        context_node_ids=context_node_ids,
        target_labels=["Dor", "Desejo"],
        limit=limit
    )
    await explorer.close()
    return await _format_traversal_results(nodes, "Dores e Desejos")




