import React, { useState, useRef, useEffect } from 'react';
import './ChatArea.css';

const ChatArea = ({ messages, onSendMessage, currentConversation, onUpdateSummary, onGenerateTriage }) => {
  const [inputMessage, setInputMessage] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async () => {
    if (!inputMessage.trim()) return;
    const message = inputMessage.trim();
    setInputMessage('');
    setIsTyping(true);
    await onSendMessage(message);
    setIsTyping(false);
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const formatTime = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit'
    });
  };


  return (
    <div className="chat-area">
      <div className="chat-header">
        <h3>
          {currentConversation ? currentConversation.title : 'Health Consultation'}
        </h3>
        {currentConversation && (
          <button onClick={onGenerateTriage} className="triage-button">
            Triage
          </button>
        )}
      </div>
      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="empty-chat">
            <div className="empty-icon">💬</div>
            <h3>Start your health consultation</h3>
            <p>Please describe your symptoms or health question, and I will provide you with professional advice.</p>
          </div>
        ) : (
          <div className="messages">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`message ${message.sender === 'user' ? 'user' : 'bot'}`}
              >
                <div className="message-avatar">
                  {message.sender === 'user' ? 'Me' : 'Dr'}
                </div>
                <div className="message-content">
                  <div className="message-text">{message.text}</div>
                  <div className="message-time">
                    {formatTime(message.timestamp)}
                  </div>
                </div>
              </div>
            ))}
            {isTyping && (
              <div className="message bot">
                <div className="message-avatar">Dr</div>
                <div className="message-content">
                  <div className="typing-indicator">
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>
      <div className="input-container">
        <div className="input-wrapper">
          <input
            type="text"
            className="message-input"
            value={inputMessage}
            onChange={(e) => setInputMessage(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Please describe your symptoms or health question..."
            maxLength={500}
            disabled={isTyping}
          />
          <button
            className="send-button"
            onClick={handleSendMessage}
            disabled={!inputMessage.trim() || isTyping}
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatArea; 