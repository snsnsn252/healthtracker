import os
import json
import chromadb
import google.generativeai as genai
from config import GEMINI_API_KEY

genai.configure(api_key=GEMINI_API_KEY)

KNOWLEDGE_BASE_FILE = "department_knowledge_base/departments.json"
CHROMA_DB_DIR = "department_chroma_db"
COLLECTION_NAME = "departments"

def create_department_vector_index():
    """
    Reads a JSON file of departments, creates vector embeddings for their content,
    and stores them in a persistent ChromaDB database.
    """
    print("Starting the creation of the department vector database...")
    
    client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    print(f"Reading department information from '{KNOWLEDGE_BASE_FILE}'...")
    try:
        with open(KNOWLEDGE_BASE_FILE, 'r', encoding='utf-8') as f:
            departments = json.load(f)
    except FileNotFoundError:
        print(f"Error: Knowledge base file not found at '{KNOWLEDGE_BASE_FILE}'. Please check the path.")
        return

    documents = [
        f"Department: {d['department']}\nDescription: {d['description']}\nKeywords: {d['keywords']}" 
        for d in departments
    ]
    metadatas = [{"department": d["department"]} for d in departments]
    ids = [f"dept_{i+1}" for i in range(len(departments))]

    if not documents:
        print("No department data found in the knowledge base file.")
        return
        
    print(f"Found {len(documents)} departments. Calling the Gemini API to generate embeddings...")
    

    result = genai.embed_documents(
        model="models/text-embedding-004",
        documents=documents
    )
    embeddings = result['embedding']

    print("Embeddings generated successfully. Adding data to ChromaDB...")
    
    collection.add(
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )

    print("-" * 50)
    print(f"Success! Vector database has been created/updated in the '{CHROMA_DB_DIR}' directory.")
    print(f"The collection '{COLLECTION_NAME}' now contains {collection.count()} items.")
    print("-" * 50)

if __name__ == '__main__':
    create_department_vector_index()