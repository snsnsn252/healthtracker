import React from 'react';
import './TriageModal.css';

const TriageModal = ({ data, onClose }) => {
  if (!data) {
    return null;
  }

  const copyToClipboard = () => {
    navigator.clipboard.writeText(data.chief_complaint_summary)
      .then(() => alert('Chief complaint summary copied to clipboard!'))
      .catch(err => console.error('Copy failed', err));
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={e => e.stopPropagation()}>
        <h3>Triage Suggestion</h3>
        <div className="modal-section">
          <h4>Suggested Department</h4>
          <p className="department">{data.suggested_department}</p>
        </div>
        <div className="modal-section">
          <h4>Summary for the Doctor</h4>
          <pre>{data.chief_complaint_summary}</pre>
        </div>
        <div className="modal-actions">
          <button onClick={copyToClipboard}>Copy Summary</button>
          <button onClick={onClose}>Close</button>
        </div>
        <div className="disclaimer">
          *Disclaimer: This suggestion is AI-generated for reference only and cannot replace a professional medical diagnosis.
        </div>
      </div>
    </div>
  );
};

export default TriageModal;
