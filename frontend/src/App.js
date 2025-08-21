import React, { useState, useEffect  } from 'react';
import './App.css';
import Timeline from './components/Timeline';
import ChatArea from './components/ChatArea';
import TriageModal from './components/TriageModal';

function App() {
  const [conversations, setConversations] = useState([]);
  const [currentConversation, setCurrentConversation] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [triageData, setTriageData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    const loadInitialConversations = async () => {
      try {
        const response = await fetch('/get_conversations');
        const data = await response.json();
        
        const formattedData = data.map(conv => ({
          id: conv.conversation_id,
          title: conv.summary_text || 'New Consultation',
          timestamp: new Date(conv.updated_at).toLocaleString(),
          summary: conv.summary_text || 'Consultation in progress...',
          conversation_id: conv.conversation_id
        }));
        
        setConversations(formattedData);
      } catch (error) {
        console.error("Failed to load conversations from backend:", error);
      }
    };
    
    loadInitialConversations();
  }, []);

  // Add new conversation
  const addNewConversation = () => {
    const newConversation = {
      id: Date.now(),
      title: 'New Conversation',
      timestamp: new Date().toLocaleString(),
      summary: 'Start a new health consultation'
    };
    
    setConversations(prev => [newConversation, ...prev]);
    setCurrentConversation(newConversation);
    setMessages([]);
  };


  const selectConversation = async (conversation) => {
    // 1. First set the currently selected conversation
    setCurrentConversation(conversation);
    
    // 2. If there's no conversation_id (meaning it's a frontend temporary creation, not yet interacted with backend), directly clear messages
    if (!conversation.conversation_id) {
        setMessages([]);
        return;
    }

    // 3. Call the new backend API to get history records
    try {
      const response = await fetch(`/conversations/${conversation.conversation_id}/history`);
      const historyData = await response.json();

      // 4. Format the backend returned data to match frontend component requirements
      const formattedMessages = historyData.map(msg => ({
        id: msg.message_id,
        text: msg.content,
        sender: msg.role === 'ai' ? 'bot' : 'user', 
        timestamp: new Date(msg.timestamp)
      }));
      
      // 5. Update message state
      setMessages(formattedMessages);

    } catch (error) {
      console.error("Failed to fetch chat history:", error);
      setMessages([]);
    }
  };


  const deleteConversation = async (conversationId) => {
    const conversationToDelete = conversations.find(conv => conv.id === conversationId);
    
    if (conversationToDelete && conversationToDelete.conversation_id) {
      try {
        const response = await fetch(`/conversations/${conversationToDelete.conversation_id}`, {
          method: 'DELETE',
        });
        const result = await response.json();
        if (!result.success) {
          console.error("Failed to delete conversation from backend:", result.error);
          alert("Failed to delete conversation, please try again later");
          return;
        }
      } catch (error) {
        console.error("Error calling delete API:", error);
        alert("Failed to delete conversation, check your network connection");
        return;
      }
    }
    
    // Only update the frontend interface after successful backend deletion (or if it was originally an unsaved conversation)
    setConversations(prev => prev.filter(conv => conv.id !== conversationId));
    
    if (currentConversation && currentConversation.id === conversationId) {
      setCurrentConversation(null);
      setMessages([]);
    }
  };


  // Send message
  const sendMessage = async (messageText) => {
    // Immediately add user message to UI
    const userMessage = {
      id: Date.now(),
      text: messageText,
      sender: 'user',
      timestamp: new Date()
    };
    setMessages(prev => [...prev, userMessage]);

    let conversationToUpdate = currentConversation;

    // If there's no current conversation, immediately create one in the frontend
    if (!conversationToUpdate) {
      conversationToUpdate = {
        id: Date.now(), // This is a frontend-specific ID
        title: 'New Conversation',
        timestamp: new Date().toLocaleString(),
        summary: '...'
        // At this moment there's no backend conversation_id yet
      };
      
      // Immediately update UI state
      setCurrentConversation(conversationToUpdate);
      setConversations(prev => [conversationToUpdate, ...prev]);
    }

    // Prepare request body
    const body = { message: messageText };
    // If there's already a conversation_id, include it
    if (conversationToUpdate.conversation_id) {
      body.conversation_id = conversationToUpdate.conversation_id;
    }

    try {
      const response = await fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await response.json();

      if (data.success) {
        const botMessage = {
          id: Date.now() + 1,
          text: data.response,
          sender: 'bot',
          timestamp: new Date()
        };
        setMessages(prev => [...prev, botMessage]);
    
        if (data.conversation_id && !conversationToUpdate.conversation_id) {
          const backendConvId = data.conversation_id;

          setCurrentConversation(prevConv => ({
            ...prevConv,
            conversation_id: backendConvId
          }));

          setConversations(prevConvs =>
            prevConvs.map(conv =>
              conv.id === conversationToUpdate.id
                ? { ...conv, conversation_id: backendConvId }
                : conv
            )
          );
        }

        if (data.summary) {
          console.log("Consultation concluded. Received summary:", data.summary);

          setCurrentConversation(prevConv => ({
            ...prevConv,
            summary: data.summary
          }));
          
          setConversations(prevConvs =>
            prevConvs.map(conv =>
              (conv.conversation_id === data.conversation_id || conv.id === conversationToUpdate.id)
                ? { ...conv, summary: data.summary }
                : conv
            )
          );
        }

      } else {
        console.error("API Error:", data.error);
      }
    } catch (error) {
      console.error("Fetch Error:", error);
    }
  };

  const handleGenerateTriage = async () => {
    if (!currentConversation || !currentConversation.conversation_id) {
      alert("Please start a conversation or select an existing one");
      return;
    }

    setIsLoading(true);
    try {
      const response = await fetch(`/conversations/${currentConversation.conversation_id}/triage`, {
        method: 'POST',
      });
      const result = await response.json();

      if (result.success) {
        setTriageData(result.data);
        setIsModalOpen(true);
      } else {
        throw new Error(result.error || "Failed to generate triage suggestion");
      }
    } catch (error) {
      console.error("Failed to generate triage suggestion:", error);
      alert(`Error: ${error.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="app">
      {isLoading && <div className="loading-overlay">Generating Suggestion...</div>}
      {isModalOpen && <TriageModal data={triageData} onClose={() => setIsModalOpen(false)} />}

      <div className="header">
        <h1> Health Tracker</h1>
        <p>Your professional health consultation assistant and health tracker</p>
      </div>
      
      <div className="main-container">
        <div className="sidebar">
          <Timeline 
            conversations={conversations}
            currentConversation={currentConversation}
            onSelectConversation={selectConversation}
            onNewConversation={addNewConversation}
            onDeleteConversation={deleteConversation}
          />
        </div>
        
        <div className="chat-container">
          <ChatArea 
            messages={messages}
            onSendMessage={sendMessage}
            currentConversation={currentConversation}
            onGenerateTriage={handleGenerateTriage}
          />
        </div>
      </div>
    </div>
  );
}

export default App; 