import React from 'react';
import './Timeline.css';

const Timeline = ({ conversations, currentConversation, onSelectConversation, onNewConversation, onDeleteConversation }) => {
  const handleDelete = (e, conversationId) => {
    e.stopPropagation(); // Prevent event bubbling to avoid triggering conversation selection
    if (window.confirm('Are you sure you want to delete this conversation?')) {
      onDeleteConversation(conversationId);
    }
  };

  return (
    <div className="timeline">
      <div className="timeline-header">
        <h3>Conversation History</h3>
        <button className="new-conversation-btn" onClick={onNewConversation}>
          + New Conversation
        </button>
      </div>
      
      <div className="timeline-content">
        {conversations.length === 0 ? (
          <div className="empty-timeline">
            <p>No conversation records yet</p>
            <p>Click "New Conversation" to start a health consultation</p>
          </div>
        ) : (
          <div className="timeline-items">
            {conversations.map((conversation, index) => (
              <div
                key={conversation.id}
                className={`timeline-item ${currentConversation?.id === conversation.id ? 'active' : ''}`}
                onClick={() => onSelectConversation(conversation)}
              >
                <div className="timeline-dot"></div>
                <div className="timeline-line"></div>
                <div className="timeline-content">
                  <div className="conversation-header">
                    <div className="conversation-title">
                      {conversation.title}
                    </div>
                    <button 
                      className="delete-btn"
                      onClick={(e) => handleDelete(e, conversation.id)}
                      title="Delete conversation"
                    >
                      ×
                    </button>
                  </div>
                  <div className="conversation-summary">
                    {conversation.summary}
                  </div>
                  <div className="conversation-time">
                    {conversation.timestamp}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default Timeline; 