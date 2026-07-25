import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { extractFromFile, saveComplaint, listComplaints, sendAgentMessage } from "../api/client";

const emptyForm = {
  complaint_source: "",
  customer_name: "",
  product_name: "",
  product_strength: "",
  batch_number: "",
  manufacturing_date: "",
  expiry_date: "",
  quantity_affected: "",
  complaint_type: "",
  complaint_date: "",
  description: "",
  risk_classification: "",
  suggested_next_action: "",
  risk_rationale: "",
  ai_summary: "",
  completeness_score: null,
  missing_fields: "",
  capa_recommendation: "",
};

// Tool 1 (Log Complaint) + Tool 2 (Edit Complaint), unified through one
// chat endpoint. The backend's classify_intent node picks the tool based
// on whether the form already has data.
export const sendMessageToAgent = createAsyncThunk(
  "complaint/sendMessageToAgent",
  async (message, { getState }) => {
    const { form } = getState().complaint;
    const fields = await sendAgentMessage(message, form);
    return { fields, userMessage: message };
  }
);

// Tool 3 (Document Extraction)
export const runExtractionFromFile = createAsyncThunk(
  "complaint/extractFromFile",
  async (file) => {
    const fields = await extractFromFile(file);
    return { fields, rawText: `Uploaded file: ${file.name}` };
  }
);

export const submitComplaint = createAsyncThunk(
  "complaint/submit",
  async (_, { getState }) => {
    const { form, rawText } = getState().complaint;
    return saveComplaint({ ...form, raw_source_text: rawText });
  }
);

export const fetchComplaints = createAsyncThunk("complaint/list", async () => {
  return listComplaints();
});

const complaintSlice = createSlice({
  name: "complaint",
  initialState: {
    form: emptyForm,
    rawText: "",
    status: "idle", // idle | extracting | extracted | saving | saved
    error: null,
    complaints: [],
    chatLog: [], // { role: "user" | "ai", text }
  },
  reducers: {
    updateField(state, action) {
      const { key, value } = action.payload;
      state.form[key] = value;
    },
    resetForm(state) {
      state.form = emptyForm;
      state.rawText = "";
      state.status = "idle";
      state.chatLog = [];
    },
    qaAnswered(state, action) {
      const { question, answer } = action.payload;
      state.chatLog.push({ role: "user", text: question });
      state.chatLog.push({ role: "ai", text: answer });
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendMessageToAgent.pending, (state, action) => {
        state.status = "extracting";
        state.error = null;
        state.chatLog.push({ role: "user", text: action.meta.arg });
      })
      .addCase(sendMessageToAgent.fulfilled, (state, action) => {
        const { fields, userMessage } = action.payload;
        state.form = { ...state.form, ...fields };
        state.rawText = state.rawText || userMessage;
        state.status = "extracted";
        const toolLabel = fields.intent === "edit" ? "Edit Complaint Tool" : "Log Complaint Tool";
        state.chatLog.push({
          role: "ai",
          text: fields.agent_reply || `${toolLabel} applied your update to the form.`,
        });
      })
      .addCase(sendMessageToAgent.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.error.message;
        state.chatLog.push({ role: "ai", text: "Sorry, I couldn't process that message." });
      })
      .addCase(runExtractionFromFile.pending, (state, action) => {
        state.status = "extracting";
        state.error = null;
        state.chatLog.push({ role: "user", text: `📄 ${action.meta.arg.name}`, isFile: true });
      })
      .addCase(runExtractionFromFile.fulfilled, (state, action) => {
        state.form = { ...state.form, ...action.payload.fields };
        state.rawText = action.payload.rawText;
        state.status = "extracted";
        state.chatLog.push({
          role: "ai",
          text:
            action.payload.fields.agent_reply ||
            "Document analysis complete — I've extracted the complaint details and run the initial risk assessment.",
        });
      })
      .addCase(runExtractionFromFile.rejected, (state, action) => {
        state.status = "idle";
        state.error = action.error.message;
        state.chatLog.push({ role: "ai", text: "Sorry, I couldn't read that document." });
      })
      .addCase(submitComplaint.pending, (state) => {
        state.status = "saving";
      })
      .addCase(submitComplaint.fulfilled, (state) => {
        state.status = "saved";
        state.form = emptyForm;
        state.rawText = "";
        state.chatLog = [];
      })
      .addCase(fetchComplaints.fulfilled, (state, action) => {
        state.complaints = action.payload;
      });
  },
});

export const { updateField, resetForm, qaAnswered } = complaintSlice.actions;
export default complaintSlice.reducer;