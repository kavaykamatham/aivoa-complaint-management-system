import axios from "axios";

const api = axios.create({ baseURL: "/api" });

export const extractFromText = (text) => api.post("/extract", { text }).then((r) => r.data);

// Unified agent chat: routes to the Log Complaint or Edit Complaint tool
// server-side depending on whether the form already has data.
export const sendAgentMessage = (message, existingFields) =>
  api.post("/agent/message", { message, existing_fields: existingFields }).then((r) => r.data);

export const extractFromFile = (file) => {
  const form = new FormData();
  form.append("file", file);
  return api.post("/extract/upload", form).then((r) => r.data);
};

export const saveComplaint = (payload) => api.post("/complaints", payload).then((r) => r.data);

export const listComplaints = () => api.get("/complaints").then((r) => r.data);

export const chatAboutComplaint = (message, complaintId) =>
  api.post("/chat", { message, complaint_id: complaintId }).then((r) => r.data);

export default api;
