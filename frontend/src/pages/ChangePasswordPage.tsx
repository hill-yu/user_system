import { useState } from "react";
import { api } from "../lib/api";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

export function ChangePasswordPage() {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentPassword || !newPassword) {
      setError("Current password and new password are required.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation must match.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");
    try {
      await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setMessage("Password changed. Please sign in again.");
      await logout();
      navigate("/login");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to change password");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Change Password</h2>
          <p>Update your own password. Existing sessions will be cleared after a successful change.</p>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>Password Update</h2>
        </div>
        <div className="section-card-body">
          <form onSubmit={handleSubmit} className="form-grid">
            <div className="field">
              <label className="field-label">Current Password</label>
              <input className="field-control" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">New Password</label>
              <input className="field-control" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">Confirm New Password</label>
              <input className="field-control" type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
            </div>
            {error && <p className="login-error">{error}</p>}
            {message && <p className="success-note">{message}</p>}
            <div>
              <button className="primary-button" type="submit" disabled={loading}>
                {loading ? "Saving..." : "Change Password"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
