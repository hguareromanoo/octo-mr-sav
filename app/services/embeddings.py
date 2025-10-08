# File: 1_populate_embeddings.py
import os
from neo4j import GraphDatabase
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# --- Configuração ---
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

openai_client = OpenAI(api_key=OPENAI_API_KEY)
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
def get_embedding(text: str, model="text-embedding-3-small"):
    text = text.replace("\n", " ")
    response = openai_client.embeddings.create(input=[text], model=model)
    return response.data[0].embedding

def populate_embeddings():
    # Nós e propriedades a serem usadas para gerar o texto do embedding
    nodes_to_embed = {
        "Persona": ["nome", "resumo", "descricao"],
        "Dor": ["nome", "descricao"],
        "Desejo": ["nome", "descricao"],
        "Argumento_Valor": ["nome", "descricao_valor"],
        "Filosofia": ["conceito", "descricao"],
        "Metodologia": ["nome", "descricao"],
        "Hardware": ["nome", "descricao"],
        "Software": ["nome", "descricao"]
    }

    with driver.session(database=NEO4J_DATABASE) as session:
        for label, properties in nodes_to_embed.items():
            print(f"Processando nós com label: {label}...")
            query = f"MATCH (n:{label}) WHERE n.embedding IS NULL RETURN id(n) as id, n"
            results = session.run(query)

            for record in results:
                node_id = record["id"]
                node_properties = record["n"]

                # Concatena as propriedades relevantes para criar um texto rico para o embedding
                text_to_embed = " ".join(str(node_properties.get(prop, '')) for prop in properties)

                if text_to_embed.strip():
                    embedding = get_embedding(text_to_embed)

                    # Salva o embedding no nó
                    update_query = """
                    MATCH (n) WHERE id(n) = $id
                    SET n.embedding = $embedding
                    """
                    session.run(update_query, id=node_id, embedding=embedding)
                    print(f"  -> Embedding adicionado ao nó {node_id} ({node_properties.get('nome', 'N/A')})")

if __name__ == "__main__":
    populate_embeddings()
    driver.close()
    print("\nProcesso de população de embeddings concluído.")