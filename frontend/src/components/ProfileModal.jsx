import { useState } from "react";
import { api } from "../services/api";

export function ProfileModal({ user, onClose, onUserUpdated, onLogout }) {
  const [name, setName] = useState(user.name || "");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState({ type: "", text: "" });

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg({ type: "", text: "" });
    try {
      const updated = await api.updateProfile({ name });
      onUserUpdated(updated);
      setMsg({ type: "success", text: "Profile updated successfully." });
      setTimeout(() => setMsg({ type: "", text: "" }), 3000);
    } catch (err) {
      setMsg({ type: "error", text: err.message });
    } finally {
      setSaving(false);
    }
  };

  const formattedDate = user.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric"
      })
    : "N/A";

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-row">
            <span className="profile-avatar-circle">
              {user.name ? user.name[0].toUpperCase() : "👤"}
            </span>
            <div>
              <h2 className="modal-heading">{user.name || "User Profile"}</h2>
              <span className="user-role-badge">{user.role}</span>
            </div>
          </div>
          <button className="modal-close-btn" onClick={onClose}>✕</button>
        </div>

        {msg.text && (
          <div className={`auth-alert ${msg.type}`}>
            <span>{msg.type === "success" ? "✓" : "✕"} {msg.text}</span>
          </div>
        )}

        <div className="modal-body">
          <form onSubmit={handleSave}>
            <div className="form-group">
              <label className="form-label">Display Name</label>
              <div className="input-action-row">
                <input
                  type="text"
                  className="form-input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  disabled={saving}
                />
                <button type="submit" className="save-btn" disabled={saving || name === user.name}>
                  {saving ? "Saving..." : "Save"}
                </button>
              </div>
            </div>
          </form>

          <div className="profile-details-grid">
            <div className="detail-item">
              <span className="detail-label">Email</span>
              <span className="detail-value">
                {user.email || "—"}
                {user.email_verified && <span className="verified-chip">✓ Verified</span>}
              </span>
            </div>

            <div className="detail-item">
              <span className="detail-label">Phone</span>
              <span className="detail-value">
                {user.phone || "—"}
                {user.phone_verified && <span className="verified-chip">✓ Verified</span>}
              </span>
            </div>

            <div className="detail-item">
              <span className="detail-label">Account Status</span>
              <span className="detail-value status-active">● {user.status}</span>
            </div>

            <div className="detail-item">
              <span className="detail-label">Member Since</span>
              <span className="detail-value">{formattedDate}</span>
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <button className="logout-btn" onClick={onLogout}>
            <span>🚪 Sign Out</span>
          </button>
        </div>
      </div>
    </div>
  );
}
