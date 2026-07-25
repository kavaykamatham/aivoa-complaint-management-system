import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { fetchComplaints } from "../store/complaintSlice";

export default function ComplaintList() {
  const dispatch = useDispatch();
  const complaints = useSelector((s) => s.complaint.complaints);

  useEffect(() => {
    dispatch(fetchComplaints());
  }, [dispatch]);

  if (!complaints.length) return null;

  return (
    <div className="card complaint-list">
      <div className="card-header">
        <h2>Logged Complaints</h2>
      </div>
      <table>
        <thead>
          <tr>
            <th>Customer</th>
            <th>Product</th>
            <th>Batch</th>
            <th>Type</th>
            <th>Risk</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {complaints.map((c) => (
            <tr key={c.id}>
              <td>{c.customer_name}</td>
              <td>{c.product_name}</td>
              <td>{c.batch_number}</td>
              <td>{c.complaint_type}</td>
              <td>
                <span className={`badge risk-${c.risk_classification}`}>
                  {c.risk_classification}
                  {c.duplicate_of ? " · possible dup" : ""}
                </span>
              </td>
              <td>{c.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
