import { useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { sendMessageToAgent, runExtractionFromFile, qaAnswered } from "../store/complaintSlice";
import { chatAboutComplaint } from "../api/client";

// This panel drives all three AIVOA Copilot tools through one chat surface:
//   1. Log Complaint Tool    — first message on an empty form
//   2. Edit Complaint Tool   — follow-up corrections once fields exist
//   3. Document Extraction   — drag/drop or browse a file
export default function AIAssistantPanel() {
  const dispatch = useDispatch();
  const status = useSelector((s) => s.complaint.status);
  const form = useSelector((s) => s.complaint.form);
  const chatLog = useSelector((s) => s.complaint.chatLog);
  const fileInputRef = useRef(null);
  const [chatInput, setChatInput] = useState("");
  const [extraQuestion, setExtraQuestion] = useState("");
  const [extraBusy, setExtraBusy] = useState(false);

  const extracting = status === "extracting";
  const hasFormData = Object.values(form).some((v) => v);

  const handleFile = (file) => {
    if (!file) return;
    dispatch(runExtractionFromFile(file));
  };

  const handleSend = () => {
    if (!chatInput.trim()) return;
    dispatch(sendMessageToAgent(chatInput));
    setChatInput("");
  };

  // Secondary free-form Q&A ("ask me anything") once a complaint is loaded —
  // kept separate from the Log/Edit tool so it never accidentally mutates
  // the form; it's read-only.
  const handleAsk = async () => {
    if (!extraQuestion.trim()) return;
    const question = extraQuestion;
    setExtraQuestion("");
    setExtraBusy(true);
    try {
      const { answer } = await chatAboutComplaint(question, form.id);
      dispatch(qaAnswered({ question, answer }));
    } finally {
      setExtraBusy(false);
    }
  };

  return (
    <div className="card">
      <div className="card-header">
        <h2>AIVOA Copilot</h2>
        <span className="ai-panel-tag">BETA</span>
      </div>
      <p className="subtitle">Drop complaint files or paste text below.</p>

      <div
        className="dropzone"
        onClick={() => fileInputRef.current.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          handleFile(e.dataTransfer.files[0]);
        }}
      >
        📎 Drag &amp; drop a complaint document here (Document Extraction Tool)
        <br />
        or click to browse — PDF, DOCX, TXT, EML
        <input
          ref={fileInputRef}
          type="file"
          hidden
          accept=".pdf,.docx,.txt,.eml"
          onChange={(e) => handleFile(e.target.files[0])}
        />
      </div>

      {chatLog.length === 0 && (
        <div className="ai-note">
          Ready to process new complaints. You can type a natural-language
          complaint ("Apollo Pharmacy reported discolored capsules in..."),
          or upload a PDF/email above. I'll extract the data and run the
          initial risk assessment. Once a complaint is loaded, just tell me
          in plain English what to fix ("actually the batch number is...")
          and I'll update the form without touching anything else.
        </div>
      )}

      <div className="chat-log">
        {chatLog.map((m, i) => (
          <div key={i} className={`chat-msg ${m.role === "user" ? "user" : "ai"}`}>
            {m.text}
          </div>
        ))}
        {extracting && <div className="chat-msg ai">Working on it…</div>}
      </div>

      {(status === "extracted" || status === "saved") && (
        <>
          {form.completeness_score !== null && form.completeness_score !== undefined && (
            <div className="insight-box">
              <div className="insight-title">Completeness Checker</div>
              {form.completeness_score}% complete
              {form.missing_fields ? ` — missing: ${form.missing_fields}` : ""}
            </div>
          )}
          {form.capa_recommendation && (
            <div className="insight-box">
              <div className="insight-title">Detailed CAPA Draft (bonus)</div>
              {form.capa_recommendation}
            </div>
          )}
        </>
      )}

      <div className="chat-row">
        <input
          placeholder={
            hasFormData
              ? "Tell me what to correct (Edit Complaint Tool)…"
              : "Type a complaint or paste a complaint email…"
          }
          value={chatInput}
          onChange={(e) => setChatInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSend()}
        />
        <button className="btn-primary" onClick={handleSend} disabled={extracting}>
          ➤
        </button>
      </div>

      {(status === "extracted" || status === "saved") && (
        <div className="chat-row" style={{ marginTop: 6 }}>
          <input
            placeholder="Ask me anything about this complaint…"
            value={extraQuestion}
            onChange={(e) => setExtraQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleAsk()}
          />
          <button className="btn-secondary" onClick={handleAsk} disabled={extraBusy}>
            Ask
          </button>
        </div>
      )}

      <p className="subtitle" style={{ marginTop: 10 }}>
        AI responses may contain errors. Please verify information. · Powered by LangGraph
      </p>
    </div>
  );
}