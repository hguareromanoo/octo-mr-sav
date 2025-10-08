# File: 2_entity_mapper_engine.py
import os
import asyncio
from typing import List, Dict, Any
from neo4j import AsyncGraphDatabase
from openai import OpenAI
from dotenv import load_dotenv
import sys

# Configurar o path para importar o módulo app
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from app.models.graph_schemas import ExtractedEntities, KnowledgeContext, NodeInfo # Importe seus schemas Pydantic

load_dotenv()

# --- Configuração ---
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


class Neo4jHybridSearch:
    """
    Encapsula a lógica de conexão e busca híbrida no Neo4j.
    Combina busca de texto completo (BM25) e busca vetorial de similaridade
    utilizando múltiplos índices específicos por label e subconsultas para garantir a compatibilidade e performance.
    """
    def __init__(self, uri, user, password):
        self._driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
        self._openai_client = OpenAI(api_key=OPENAI_API_KEY)
        self.labels_to_index = ["Persona", "Dor", "Desejo", "Argumento_Valor", "Filosofia", "Metodologia", "Hardware", "Software"]

    async def close(self):
        await self._driver.close()

    async def create_indexes(self):
        """
        Cria um índice full-text e um vetorial para CADA label especificado.
        """
        text_properties = "[n.nome, n.descricao, n.resumo, n.palavras_chave, n.texto, n.descricao_valor, n.conceito]"
        async with self._driver.session(database=NEO4J_DATABASE) as session:
            for label in self.labels_to_index:
                fulltext_index_name = f"fulltext_{label}_idx"
                await session.run(f"""
                CREATE FULLTEXT INDEX {fulltext_index_name} IF NOT EXISTS
                FOR (n:{label}) ON EACH {text_properties}
                """)
                # print(f"Índice Full-text '{fulltext_index_name}' verificado/criado.")

                vector_index_name = f"vector_{label}_idx"
                await session.run(f"""
                CREATE VECTOR INDEX {vector_index_name} IF NOT EXISTS
                FOR (n:{label}) ON (n.embedding)
                OPTIONS {{ indexConfig: {{
                    `vector.dimensions`: 1536,
                    `vector.similarity_function`: 'cosine'
                }} }}
                """)
                # print(f"Índice Vetorial '{vector_index_name}' verificado/criado.")
        print("Verificação de todos os índices Full-Text e Vetoriais concluída.")


    async def _get_embedding(self, text: str, model="text-embedding-3-small") -> List[float]:
        text = text.replace("\n", " ")
        response = self._openai_client.embeddings.create(input=[text], model=model)
        return response.data[0].embedding

    def _reciprocal_rank_fusion(self, *results_lists: List[List[Dict]], k: int = 60) -> List[Dict]:
        ranked_items = {}
        for results in results_lists:
            for rank, item in enumerate(results):
                node_id = item['node']['id']
                if node_id not in ranked_items:
                    ranked_items[node_id] = {'score': 0, 'node': item['node']}
                ranked_items[node_id]['score'] += 1 / (k + rank + 1)
        return sorted(ranked_items.values(), key=lambda x: x['score'], reverse=True)

    async def _execute_hybrid_query(self, subquery_parts: List[str], params: Dict) -> List[Dict]:
        """
        Executa a consulta final usando a sintaxe de subconsulta CALL () {...}
        para unir, ordenar e limitar os resultados corretamente, evitando warnings de depreciação.
        """
        if not subquery_parts:
            return []
            
        union_query = " UNION ALL ".join(subquery_parts)
        
        # --- CORREÇÃO DE DEPRECIAÇÃO APLICADA AQUI ---
        # Usa a sintaxe CALL () { ... } para estar em conformidade com as versões mais recentes do Cypher.
        full_query = f"""
        CALL () {{
            {union_query}
        }}
        WITH node, score
        ORDER BY score DESC
        LIMIT $limit
        RETURN {{id: elementId(node), labels: labels(node), properties: properties(node)}} AS node, score
        """
        
        async with self._driver.session(database=NEO4J_DATABASE) as session:
            result = await session.run(full_query, **params)
            return [{"node": record["node"], "score": record["score"]} async for record in result]

    async def _search_bm25(self, query_string: str, labels: List[str], limit: int = 10) -> List[Dict]:
        """Prepara e executa la busca BM25."""
        subquery_parts = []
        params = {'query_string': query_string, 'limit': limit}
        relevant_labels = [l for l in labels if l in self.labels_to_index]

        for label in relevant_labels:
            index_name = f"fulltext_{label}_idx"
            subquery_parts.append(f"CALL db.index.fulltext.queryNodes('{index_name}', $query_string) YIELD node, score RETURN node, score")
        
        return await self._execute_hybrid_query(subquery_parts, params)

    async def _search_vector(self, query_string: str, labels: List[str], limit: int = 10) -> List[Dict]:
        """Prepara e executa a busca vetorial."""
        query_vector = await self._get_embedding(query_string)
        subquery_parts = []
        params = {'vector': query_vector, 'limit': limit}
        relevant_labels = [l for l in labels if l in self.labels_to_index]

        for label in relevant_labels:
            index_name = f"vector_{label}_idx"
            subquery_parts.append(f"CALL db.index.vector.queryNodes('{index_name}', $limit, $vector) YIELD node, score RETURN node, score")

        return await self._execute_hybrid_query(subquery_parts, params)

    async def hybrid_search(self, query_string: str, labels: List[str], limit: int = 5) -> List[Dict]:
        if not query_string or not query_string.strip():
            return []
            
        bm25_results_task = self._search_bm25(query_string, labels, limit=limit*2)
        vector_results_task = self._search_vector(query_string, labels, limit=limit*2)
        
        bm25_results, vector_results = await asyncio.gather(bm25_results_task, vector_results_task)

        fused_results = self._reciprocal_rank_fusion(bm25_results, vector_results)
        return [res['node'] for res in fused_results[:limit]]


async def map_entities_to_nodes(entities: ExtractedEntities) -> KnowledgeContext:
    search_engine = Neo4jHybridSearch(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    entity_to_labels_map = {
        "dores_verbalizadas": ["Dor"], "desejos_expressos": ["Desejo", "Argumento_Valor"],
        "hardware_software": ["Hardware", "Software"],
        "termos_tecnicos": ["Filosofia", "Metodologia", "Hardware", "Software"],
        "context_markers": ["Persona"], "especialidade": ["Persona"], "experiencia": ["Persona"], "course_interest": ["Curso"]
    }
    all_found_nodes, search_tasks = [], []

    # Use dictionary access instead of .model_dump() since entities is a Pydantic model but we access it normally
    entity_dict = {
        "especialidade": entities.especialidade,
        "experiencia": entities.experiencia, 
        "dores_verbalizadas": entities.dores_verbalizadas,
        "desejos_expressos": entities.desejos_expressos,
        "hardware_software": entities.hardware_software,
        "termos_tecnicos": entities.termos_tecnicos,
        "context_markers": entities.context_markers,
        "course_interest": entities.course_interest,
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
    return KnowledgeContext(retrieved_nodes=all_found_nodes)

# =============================================================================
# EXEMPLO DE USO
# =============================================================================
async def main():
    print("Inicializando o motor de busca e criando múltiplos índices (se necessário)...")
    search_engine_setup = Neo4jHybridSearch(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    await search_engine_setup.create_indexes()
    await search_engine_setup.close()
    print("="*40 + "\nÍndices prontos.\n" + "="*40 + "\n")

    print("--- Cenário 1: Especialista Analógico ---")
    extracted_data_1 = ExtractedEntities(
        especialidade="implantodontista", experiencia="+20 anos",
        dores_verbalizadas=["meu protético está se aposentando", "preciso me atualizar"],
        desejos_expressos=["quero mais previsibilidade", "preciso de um novo estímulo"]
    )
    knowledge_context_1 = await map_entities_to_nodes(extracted_data_1)
    print("Entidades Extraídas:", extracted_data_1.model_dump_json(indent=2))
    print("\nContexto Recuperado do Grafo (Nós Mapeados):")
    for node in knowledge_context_1.retrieved_nodes:
        print(f"- ID: {node.id}, Labels: {node.labels}, Props: {list(node.properties.keys())}")

    print("\n\n--- Cenário 2: Recém-Especializado ---")
    extracted_data_2 = ExtractedEntities(
        especialidade="Implantodontia", experiencia="acabei de me formar como especialista",
        dores_verbalizadas=["falta segurança nas cirurgias", "medo de errar perto do nervo"],
        desejos_expressos=["quero ter maior conhecimento e confiança"], termos_tecnicos=["cirurgia guiada"]
    )
    knowledge_context_2 = await map_entities_to_nodes(extracted_data_2)
    print("Entidades Extraídas:", extracted_data_2.model_dump_json(indent=2))
    print("\nContexto Recuperado do Grafo (Nós Mapeados):")
    for node in knowledge_context_2.retrieved_nodes:
        print(f"- ID: {node.id}, Labels: {node.labels}, Props: {list(node.properties.keys())}")


if __name__ == "__main__":
    asyncio.run(main())


