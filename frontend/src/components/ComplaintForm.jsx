import { useDispatch, useSelector } from "react-redux";
import { updateField, resetForm, submitComplaint, fetchComplaints } from "../store/complaintSlice";

const placeholder = (extracted) => (extracted ? "" : "Awaiting AI extraction...");

function Field({ label, name, type = "text", options }) {
  const dispatch = useDispatch();
  const value = useSelector((s) => s.complaint.form[name]) || "";
  const status = useSelector((s) => s.complaint.status);
  const extracted = status === "extracted" || status === "saving" || value;

  const onChange = (e) => dispatch(updateField({ key: name, value: e.target.value }));

  return (
    <div className="field">
      <label>{label}</label>
      {options ? (
        <select value={value} onChange={onChange}>
          <option value="">{placeholder(extracted)}</option>
          {options.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      ) : type === "textarea" ? (
        <textarea value={value} onChange={onChange} placeholder={placeholder(extracted)} />
      ) : (
        <input type={type} value={value} onChange={onChange} placeholder={placeholder(extracted)} />
      )}
    </div>
  );
}

export default function ComplaintForm() {
  const dispatch = useDispatch();
  const status = useSelector((s) => s.complaint.status);
  const form = useSelector((s) => s.complaint.form);

  const ready = status === "extracted" || status === "saving" || status === "saved";

  const handleSave = async () => {
    await dispatch(submitComplaint());
    dispatch(fetchComplaints());
  };

  return (
    <div className="card">
      <div className="card-header">
        <h2>Log Customer Complaint</h2>
        <span className={`badge ${ready ? "ready" : "pending"}`}>
          {status === "saved" ? "Saved" : ready ? "● Ready to Commit" : "Pending Triage"}
        </span>
      </div>
      <p className="subtitle">API &amp; FDF Quality Assurance Module</p>

      <div className="section-label">1. ORIGIN &amp; CUSTOMER DETAILS</div>
      <div className="field-row">
        <Field label="Complaint Source" name="complaint_source" />
        <Field label="Customer Name" name="customer_name" />
      </div>

      <div className="section-label">2. PRODUCT &amp; BATCH IDENTIFICATION</div>
      <div className="field-row">
        <Field label="Product Name" name="product_name" />
        <Field label="Product Strength" name="product_strength" />
      </div>
      <div className="field-row">
        <Field label="Batch / Lot Number" name="batch_number" />
        <Field label="Affected Quantity" name="quantity_affected" />
      </div>
      <div className="field-row">
        <Field label="Manufacturing Date" name="manufacturing_date" />
        <Field label="Expiry Date" name="expiry_date" />
      </div>

      <div className="section-label">3. DEFECT ANALYSIS</div>
      <Field label="Complaint Category" name="complaint_type" />
      <Field label="Complaint Description" name="description" type="textarea" />

      {/* AI Copilot Risk Assessment — populated by the Log/Edit Complaint
          tools, but editable here just like the rest of the form. This
          mirrors the reference demo, where the AI's risk output lives
          inside the intake form itself rather than only in the chat panel. */}
      <div className="risk-box">
        <div className="risk-box-title">🛡 AI copilot risk assessment</div>
        <div className="field-row">
          <Field
            label="Severity (Suggested)"
            name="risk_classification"
            options={["Minor", "Major", "Critical"]}
          />
          <Field label="Suggested Next Action" name="suggested_next_action" />
        </div>
        <Field label="Initial Risk Assessment" name="risk_rationale" type="textarea" />
      </div>

      <div className="form-actions">
        <button className="btn-secondary" onClick={() => dispatch(resetForm())}>
          Reset Form
        </button>
        <button className="btn-primary" onClick={handleSave} disabled={status === "saving"}>
          {status === "saving" ? "Committing..." : "Commit to QMS Ledger"}
        </button>
      </div>
    </div>
  );
}