# HealthTracker - Health Consultation Assistant

A health consultation web application based on React + Flask + Gemini API.

## Features

- 🏥 Professional health consultation interface
- 📅 Left-side timeline showing conversation history
- 💬 Real-time chat functionality with medical record tracking
- 🤖 Intelligent responses powered by Gemini AI
- 🏥 Department triage suggestions using vector search
- 📊 Structured medical record management
- 📱 Responsive design, supports mobile devices

## Project Structure

```
healthtracker/
├── app.py              # Flask backend service
├── config.py           # Configuration file
├── requirements.txt    # Python dependencies
├── frontend/           # React frontend
└── .env.example        # Environment variables template
```

## Installation and Running

**⚠️ Important**: This project requires Python 3.8-3.12. Python 3.13+ is not yet fully supported.

### 1. Create and activate virtual environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate
```

### 2. Install Python dependencies

```bash
# Install basic dependencies
pip install -r requirements.txt

# Install chromadb separately (required for department triage)
pip install --only-binary=all chromadb
```

### 3. Configure API Key

Use environment variables (recommended):

1) Copy `.env.example` to `.env`
2) Put your key in `.env`:
```bash
GEMINI_API_KEY=your_api_key_here
```

Alternatively, export in your shell:
```bash
export GEMINI_API_KEY=your_api_key_here
```

`config.py` will automatically load `.env` via python-dotenv.

### 4. Start the backend service

```bash
python3 app.py
```

The backend service will run at http://localhost:5000

### 5. Install frontend dependencies

```bash
cd frontend
npm install
```

### 6. Start the frontend service

```bash
npm start
```

The frontend app will run at http://localhost:3000

### 7. Deactivate virtual environment (when done)

```bash
deactivate
```

## Usage Instructions

1. Open your browser and visit http://localhost:3000
2. Click the "New Conversation" button on the left to start a consultation
3. Enter your health question in the chat area on the right
4. The system will use Gemini AI to provide professional advice
5. All conversations will be saved in the left timeline

## Tech Stack

- **Frontend**: React 18, CSS3
- **Backend**: Flask, Flask-CORS
- **AI**: Google Gemini API (Gemini 2.5 Flash)
- **Database**: SQLite (conversations), ChromaDB (vector search)
- **Styling**: Custom CSS, responsive design

## Development Notes

- Frontend uses React Hooks for state management
- Backend provides RESTful API with Flask
- Supports CORS for cross-origin requests
- Uses environment variables to manage API keys
- Implements medical record tracking and department triage
- Uses ChromaDB for semantic search of medical departments

## Notes

- Ensure your Gemini API key is valid
- Frontend development server runs on port 3000 by default
- Backend API service runs on port 5000
- It is recommended to use environment variables for sensitive information in production 