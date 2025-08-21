
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from config import GEMINI_API_KEY, system_instruction_robot, SYSTEM_PROMPT_UPDATE_RECORD, SYSTEM_PROMPT_HYBRID_DIRECTOR, SYSTEM_PROMPT_GENERATE_SUGGESTION, SYSTEM_PROMPT_TRIAGE, SYSTEM_PROMPT_SUGGEST_DEPARTMENT

import google.generativeai as genai
from google.generativeai.types import GenerateContentResponse

import os
import sqlite3
import json
import uuid
import re
import requests
import chromadb

DB_FILE = "medical_bot.db"

# DB SQLite
def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    # Create conversations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            conversation_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'inquiring', 
            medical_record TEXT NOT NULL,
            final_suggestion TEXT,
            summary_text TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    # Create chat_history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            message_id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversation_id) REFERENCES conversations (conversation_id)
        );
    """)
    # Create trigger to auto-update timestamp
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS update_conversations_updated_at
        AFTER UPDATE ON conversations FOR EACH ROW
        BEGIN
            UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE conversation_id = OLD.conversation_id;
        END;
    """)
    conn.commit()
    conn.close()
    print("Database initialized.")


app = Flask(__name__)
CORS(app)  # Enable CORS support

# Initialize Gemini client using env var
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
# client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
client = genai.GenerativeModel("gemini-2.5-flash")

# Initialize ChromaDB Client（once）
try:
    department_chroma_client = chromadb.PersistentClient(path="department_chroma_db")
    department_collection = department_chroma_client.get_or_create_collection(name="departments")
    print("ChromaDB client initialized successfully.")
except Exception as e:
    department_collection = None
    print(f"Error initializing ChromaDB client: {e}")


@app.route('/')
def index():
    return 'API server is running.'


@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        user_message = data.get('message', '')
        
        conversation_id = data.get('conversation_id')
        user_id = "default_user"

        conn = get_db_connection()
        cursor = conn.cursor()

        if not conversation_id:
            # New conversation
            conversation_id = str(uuid.uuid4())
            initial_record = {
                "chief_complaint": user_message,
                "present_illness": { "onset_time*": "", "main_symptoms*": [], "accompanying_symptoms": {"fever_condition*": ""} },
                "past_history": { "allergy_history": "" }
            }
            cursor.execute(
                "INSERT INTO conversations (conversation_id, user_id, medical_record) VALUES (?, ?, ?)",
                (conversation_id, user_id, json.dumps(initial_record))
            )
            current_record_dict = initial_record
        else:
            # Existing conversation
            cursor.execute("SELECT medical_record FROM conversations WHERE conversation_id = ?", (conversation_id,))
            result = cursor.fetchone()
            if not result:
                return jsonify({'success': False, 'error': 'Conversation ID not found.'}), 404
            current_record_dict = json.loads(result['medical_record'])
        
        # Log the user's message
        cursor.execute(
            "INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)",
            (conversation_id, 'user', user_message)
        )
        conn.commit()

        # Step 2: Call LLM to update the medical record
        update_prompt = SYSTEM_PROMPT_UPDATE_RECORD.format(
            current_record=json.dumps(current_record_dict, ensure_ascii=False),
            user_message=user_message
        )
        
        response_update: GenerateContentResponse = client.generate_content(update_prompt)
        
        # The LLM's entire output should be the JSON string
        updated_record_json = response_update.text
        print("LLM returned content:", updated_record_json)
        updated_record_json = re.sub(r"^```json\s*|```$", "", updated_record_json.strip(), flags=re.MULTILINE)
        updated_record_dict = json.loads(updated_record_json)


        # Validate and save the updated record
        try:
            updated_record_dict = json.loads(updated_record_json)
            cursor.execute(
                "UPDATE conversations SET medical_record = ? WHERE conversation_id = ?",
                (json.dumps(updated_record_dict, ensure_ascii=False), conversation_id)
            )
            conn.commit()
        except json.JSONDecodeError:
            # Handle cases where the LLM doesn't return valid JSON
            return jsonify({'success': False, 'error': 'Failed to parse LLM response into JSON.'}), 500

        # Step 3: Clinical Thinking Engine

        # 1. Get full conversation history to provide context
        cursor.execute("SELECT role, content FROM chat_history WHERE conversation_id = ? ORDER BY timestamp ASC", (conversation_id,))
        history_rows = cursor.fetchall()
        conversation_history = '\n'.join([f"{row['role']}: {row['content']}" for row in history_rows]) if history_rows else ""

        # 2. Call the "Case Director" LLM to decide the next action
        director_prompt = SYSTEM_PROMPT_HYBRID_DIRECTOR + f"\n\n**INPUT:**\n- conversation_history: \"{conversation_history}\"\n- current_record: {json.dumps(updated_record_dict, ensure_ascii=False)}"
        
        director_response: GenerateContentResponse = client.generate_content(director_prompt)
        director_decision_json = re.sub(r"^```json\s*|```$", "", director_response.text.strip(), flags=re.MULTILINE)
        
        ai_response_text = ""
        summary_for_frontend = ""

        try:
            decision = json.loads(director_decision_json)
            action = decision.get("action")

            # 3. Execute the action decided by the Director
            if action == "ASK_QUESTION":
                # ACTION: Ask the user a clarifying question.
                ai_response_text = decision.get("question_to_ask", "Could you please tell me more?")
                # Log the AI's question to the database
                cursor.execute(
                    "INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)",
                    (conversation_id, 'ai', ai_response_text)
                )
                conn.commit()

            elif action == "PROVIDE_DIAGNOSIS":
                # ACTION: Generate the final analysis and suggestions.
                print(f"INFO: Action is PROVIDE_DIAGNOSIS for conversation {conversation_id}.")
                
                # Call the "Diagnosis Expert" LLM
                suggestion_prompt = SYSTEM_PROMPT_GENERATE_SUGGESTION + f"\n\n**Conversation History:**\n{conversation_history}\n\n**Structured Medical Record:**\n{json.dumps(updated_record_dict, ensure_ascii=False)}"
                suggestion_response: GenerateContentResponse = client.generate_content(suggestion_prompt)
                ai_response_text = suggestion_response.text

                # Log the final AI suggestion to the database
                cursor.execute(
                    "INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)",
                    (conversation_id, 'ai', ai_response_text)
                )
                
                # Generate a short summary for the conversation list view
                summary_prompt = "Summarize the following medical conversation into a short title (less than 10 words):\n" + conversation_history
                summary_response: GenerateContentResponse = client.generate_content(summary_prompt)
                summary_for_frontend = summary_response.text.strip()
                
                # Update conversation status to 'concluded' and save all final data
                cursor.execute(
                    "UPDATE conversations SET status = 'concluded', final_suggestion = ?, summary_text = ? WHERE conversation_id = ?",
                    (ai_response_text, summary_for_frontend, conversation_id)
                )
                conn.commit()

            else:
                ai_response_text = "I'm not sure what to ask next. Could you provide more information?"
                cursor.execute(
                    "INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)",
                    (conversation_id, 'ai', ai_response_text)
                )
                conn.commit()

        except json.JSONDecodeError:
            print(f"ERROR: Failed to parse director LLM response. Raw response: {director_decision_json}")
            ai_response_text = "I'm sorry, my internal processing had an issue. Could you please try rephrasing?"
            cursor.execute(
                "INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)",
                (conversation_id, 'ai', ai_response_text)
            )
            conn.commit()
        conn.close()

        response_data = {
            'success': True,
            'response': ai_response_text,
            'conversation_id': conversation_id
        }
        if summary_for_frontend:
            response_data['summary'] = summary_for_frontend

        return jsonify(response_data)
    except Exception as e:
        print(f"An error occurred: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/get_conversations', methods=['GET'])
def get_conversations():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT conversation_id, summary_text, status, updated_at 
            FROM conversations 
            ORDER BY updated_at DESC
        """)
        
        conversations_list = cursor.fetchall()
        conn.close()
        
        conversations_dict = [dict(row) for row in conversations_list]
        
        return jsonify(conversations_dict)
    except Exception as e:
        print(f"An error occurred while fetching conversations: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/conversations/<string:conversation_id>', methods=['DELETE'])
def delete_conversation(conversation_id):
    if not conversation_id:
        return jsonify({'success': False, 'error': 'Conversation ID is required.'}), 400
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM chat_history WHERE conversation_id = ?", (conversation_id,))
        cursor.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))
        
        conn.commit()
        conn.close()
        
        if cursor.rowcount > 0:
            return jsonify({'success': True, 'message': 'Conversation deleted successfully.'})
        else:
            return jsonify({'success': False, 'error': 'Conversation not found.'}), 404
            
    except Exception as e:
        print(f"An error occurred while deleting conversation {conversation_id}: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/conversations/<string:conversation_id>/history', methods=['GET'])
def get_chat_history(conversation_id):
    if not conversation_id:
        return jsonify({'success': False, 'error': 'Conversation ID is required.'}), 400
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT message_id, role, content, timestamp 
            FROM chat_history 
            WHERE conversation_id = ? 
            ORDER BY timestamp ASC
        """, (conversation_id,))
        
        history_rows = cursor.fetchall()
        conn.close()
        
        history_list = [dict(row) for row in history_rows]
        
        return jsonify(history_list)
        
    except Exception as e:
        print(f"An error occurred while fetching chat history for {conversation_id}: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/conversations/<string:conversation_id>/triage', methods=['POST'])
def generate_triage_suggestion(conversation_id):
    if not conversation_id:
        return jsonify({'success': False, 'error': 'Conversation ID is required.'}), 400
    
    try:
        conn = get_db_connection()
        record_row = conn.execute("SELECT medical_record FROM conversations WHERE conversation_id = ?", (conversation_id,)).fetchone()
        
        if not record_row:
            conn.close()
            return jsonify({'success': False, 'error': 'Conversation not found.'}), 404
        
        medical_record_dict = json.loads(record_row['medical_record'])
        
        history_rows = conn.execute("SELECT role, content FROM chat_history WHERE conversation_id = ? ORDER BY timestamp ASC", (conversation_id,)).fetchall()
        conn.close()
        conversation_history = '\n'.join([f"{row['role']}: {row['content']}" for row in history_rows])

        # --- RAG Flow for Department Suggestion ---

        # 1. Generate Query from user's record
        chief_complaint = medical_record_dict.get("chief_complaint", "")
        main_symptoms = medical_record_dict.get("present_illness", {}).get("main_symptoms*", [])
        symptoms_str = ", ".join(main_symptoms)
        search_query = f"Patient's chief complaint: {chief_complaint}; Main symptoms: {symptoms_str}"

        # 2. Retrieve relevant documents from ChromaDB
        if department_collection is None:
            return jsonify({'success': False, 'error': 'Department collection is not available.'}), 500

        embedding_result = genai.embed_content(
            model="models/text-embedding-004",
            content=search_query
        )

        query_embedding = embedding_result["embedding"]

        results = department_collection.query(
            query_embeddings=[query_embedding],
            n_results=3 # Retrieve top 3 most relevant departments
        )
        
        retrieved_documents = results['documents'][0]
        retrieved_context = "\n\n---\n\n".join(retrieved_documents)
        
        # 3. Augment the prompt with the retrieved context
        final_prompt = SYSTEM_PROMPT_SUGGEST_DEPARTMENT.format(
            medical_record=json.dumps(medical_record_dict, ensure_ascii=False),
            chat_history=conversation_history,
            retrieved_context=retrieved_context
        )
        
        # 4. Generate the final response from the LLM
        response = client.generate_content(final_prompt)
        
        raw_text = response.text
        start_index = raw_text.find('{')
        end_index = raw_text.rfind('}')

        if start_index != -1 and end_index != -1 and end_index > start_index:
            json_str = raw_text[start_index:end_index+1]
            triage_data = json.loads(json_str)
            
            transformed_data = {
                "suggested_department": triage_data.get("recommended_department", ""),
                "chief_complaint_summary": triage_data.get("reasoning", "")
            }
            
            return jsonify({'success': True, 'data': transformed_data})
        else:
            raise json.JSONDecodeError("Could not find a valid JSON object in the AI's response.", raw_text, 0)

    except json.JSONDecodeError as e:
        print(f"JSON Decode Error: {e}")
        return jsonify({'success': False, 'error': 'AI response was not valid JSON.'}), 500
    except Exception as e:
        print(f"An error occurred during triage generation for {conversation_id}: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
            

if __name__ == '__main__':
    init_db() 
    app.run(debug=True, port=5000, host='0.0.0.0') 