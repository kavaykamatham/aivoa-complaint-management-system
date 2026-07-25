import ComplaintForm from "./components/ComplaintForm";
import AIAssistantPanel from "./components/AIAssistantPanel";
import ComplaintList from "./components/ComplaintList";

export default function App() {
  return (
    <div className="app-shell">
      <div className="app-header">
        <h1>AIVOA · AI-Powered Customer Complaint Management System</h1>
      </div>
      <div className="grid">
        <ComplaintForm />
        <AIAssistantPanel />
      </div>
      <ComplaintList />
    </div>
  );
}
