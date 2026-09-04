import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { StatusBadge } from "../components/ui/StatusBadge";
import type { UserResponse } from "../types/api";
import { formatDatetime } from "../lib/format";
import { useAuth } from "../contexts/AuthContext";

function getAllowedRoleOptions(currentRole: string | undefined, target: UserResponse): Array<"super_user" | "admin" | "viewer"> {
  if (currentRole !== "super_user") {
    return ["viewer"];
  }
  if (target.role === "super_user") {
    return ["super_user"];
  }
  return ["admin", "viewer"];
}

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<UserResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [newUsername, setNewUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<"admin" | "viewer">("viewer");
  const [createError, setCreateError] = useState("");

  const [actionError, setActionError] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [busyAction, setBusyAction] = useState<string>("");
  const [draftNames, setDraftNames] = useState<Record<number, string>>({});
  const [draftRoles, setDraftRoles] = useState<Record<number, "super_user" | "admin" | "viewer">>({});
  const [draftPasswords, setDraftPasswords] = useState<Record<number, string>>({});

  const isSuperUser = currentUser?.role === "super_user";
  const isAdmin = currentUser?.role === "admin";
  const canManageUsers = isSuperUser || isAdmin;

  const loadUsers = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.listUsers();
      setUsers(data.items);
      setDraftNames(
        Object.fromEntries(data.items.map((item) => [item.id, item.username])),
      );
      setDraftRoles(
        Object.fromEntries(
          data.items.map((item) => [item.id, item.role as "super_user" | "admin" | "viewer"]),
        ),
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load users");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadUsers();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError("");
    setActionMessage("");
    try {
      await api.createUser({
        username: newUsername,
        password: newPassword,
        role: newRole,
        parent_user_id: isAdmin ? currentUser.id : undefined,
      });
      setShowCreate(false);
      setNewUsername("");
      setNewPassword("");
      setNewRole("viewer");
      setActionMessage("User created.");
      await loadUsers();
    } catch (err: unknown) {
      setCreateError(err instanceof Error ? err.message : "Failed to create user");
    }
  };

  const runAction = async (key: string, action: () => Promise<void>) => {
    setBusyAction(key);
    setActionError("");
    setActionMessage("");
    try {
      await action();
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyAction("");
    }
  };

  const handleRename = async (target: UserResponse) => {
    const nextName = draftNames[target.id]?.trim();
    if (!nextName) {
      setActionError("Username is required.");
      return;
    }
    await runAction(`rename-${target.id}`, async () => {
      await api.updateUser(target.id, {
        username: nextName,
        parent_user_id: target.parent_user_id,
      });
      setActionMessage(`Updated user #${target.id}.`);
      await loadUsers();
    });
  };

  const handleStatusToggle = async (target: UserResponse) => {
    const nextStatus = target.status === "active" ? "disabled" : "active";
    await runAction(`status-${target.id}`, async () => {
      await api.updateUserStatus(target.id, { status: nextStatus });
      setActionMessage(`Updated status for user #${target.id}.`);
      await loadUsers();
    });
  };

  const handleRoleChange = async (target: UserResponse) => {
    const nextRole = draftRoles[target.id];
    if (!nextRole || nextRole === target.role) {
      return;
    }
    await runAction(`role-${target.id}`, async () => {
      await api.updateUserRole(target.id, { role: nextRole });
      setActionMessage(`Updated role for user #${target.id}.`);
      await loadUsers();
    });
  };

  const handleResetPassword = async (target: UserResponse) => {
    const newPasswordValue = draftPasswords[target.id]?.trim();
    if (!newPasswordValue) {
      setActionError("New password is required.");
      return;
    }
    await runAction(`password-${target.id}`, async () => {
      await api.resetUserPassword(target.id, { new_password: newPasswordValue });
      setDraftPasswords((current) => ({ ...current, [target.id]: "" }));
      setActionMessage(`Password reset for user #${target.id}.`);
    });
  };

  const canEditTarget = (target: UserResponse): boolean => {
    if (isSuperUser) {
      return target.id !== currentUser?.id;
    }
    return isAdmin && target.role === "viewer" && target.parent_user_id === currentUser?.id;
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Users</h2>
          <p>Manage usernames, status, roles, and password resets within your allowed hierarchy.</p>
        </div>
        {canManageUsers && (
          <button className="primary-button" onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? "Cancel" : "Create User"}
          </button>
        )}
      </div>

      {showCreate && (
        <div className="section-card">
          <div className="section-card-header">
            <h2>Create User</h2>
          </div>
          <div className="section-card-body">
            <form onSubmit={handleCreate} className="form-grid">
              <div className="inline-fields">
                <div className="field">
                  <label className="field-label">Username</label>
                  <input className="field-control" value={newUsername} onChange={(e) => setNewUsername(e.target.value)} required />
                </div>
                <div className="field">
                  <label className="field-label">Password</label>
                  <input className="field-control" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
                </div>
                {isSuperUser && (
                  <div className="field">
                    <label className="field-label">Role</label>
                    <select className="field-control" value={newRole} onChange={(e) => setNewRole(e.target.value as "admin" | "viewer")}>
                      <option value="admin">admin</option>
                      <option value="viewer">viewer</option>
                    </select>
                  </div>
                )}
              </div>
              {createError && <p className="login-error">{createError}</p>}
              <div>
                <button className="primary-button" type="submit">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {error && <p className="login-error">{error}</p>}
      {actionError && <p className="login-error">{actionError}</p>}
      {actionMessage && <p className="success-note">{actionMessage}</p>}

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Username</th>
              <th>Role</th>
              <th>Status</th>
              <th>Parent</th>
              <th>Created</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={7} className="empty-cell">Loading...</td></tr>
            ) : users.length === 0 ? (
              <tr><td colSpan={7} className="empty-cell">No users found.</td></tr>
            ) : (
              users.map((target) => {
                const editable = canEditTarget(target);
                const roleOptions = getAllowedRoleOptions(currentUser?.role, target);
                return (
                  <tr key={target.id}>
                    <td>{target.id}</td>
                    <td>
                      {editable ? (
                        <div className="action-cell">
                          <input
                            className="field-control"
                            value={draftNames[target.id] ?? ""}
                            onChange={(e) => setDraftNames((current) => ({ ...current, [target.id]: e.target.value }))}
                          />
                          <button
                            className="secondary-button"
                            onClick={() => void handleRename(target)}
                            disabled={busyAction === `rename-${target.id}`}
                          >
                            Save
                          </button>
                        </div>
                      ) : (
                        target.username
                      )}
                    </td>
                    <td>
                      {isSuperUser && target.role !== "super_user" ? (
                        <div className="action-cell">
                          <select
                            className="field-control"
                            value={draftRoles[target.id] ?? target.role}
                            onChange={(e) =>
                              setDraftRoles((current) => ({
                                ...current,
                                [target.id]: e.target.value as "super_user" | "admin" | "viewer",
                              }))
                            }
                          >
                            {roleOptions.map((role) => (
                              <option key={role} value={role}>
                                {role}
                              </option>
                            ))}
                          </select>
                          <button
                            className="secondary-button"
                            onClick={() => void handleRoleChange(target)}
                            disabled={busyAction === `role-${target.id}` || draftRoles[target.id] === target.role}
                          >
                            Apply
                          </button>
                        </div>
                      ) : (
                        <StatusBadge status={target.role} />
                      )}
                    </td>
                    <td><StatusBadge status={target.status} /></td>
                    <td>{target.parent_user_id ?? "--"}</td>
                    <td>{formatDatetime(target.created_at)}</td>
                    <td>
                      {editable ? (
                        <div className="action-stack">
                          <button
                            className="secondary-button"
                            onClick={() => void handleStatusToggle(target)}
                            disabled={busyAction === `status-${target.id}`}
                          >
                            {target.status === "active" ? "Disable" : "Enable"}
                          </button>
                          <div className="action-cell">
                            <input
                              className="field-control"
                              type="password"
                              placeholder="New password"
                              value={draftPasswords[target.id] ?? ""}
                              onChange={(e) => setDraftPasswords((current) => ({ ...current, [target.id]: e.target.value }))}
                            />
                            <button
                              className="secondary-button"
                              onClick={() => void handleResetPassword(target)}
                              disabled={busyAction === `password-${target.id}`}
                            >
                              Reset
                            </button>
                          </div>
                        </div>
                      ) : (
                        <span className="empty-note">No actions</span>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
