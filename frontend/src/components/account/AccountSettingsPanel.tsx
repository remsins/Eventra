import { useState, type FormEvent } from "react";
import {
  AuthApiError,
  changeAccountPassword,
} from "../../lib/authApi";

type AccountSettingsPanelProps = {
  accessToken: string;
  email: string;
  role: "user" | "admin";
  onSessionExpired: () => void;
};

function AccountSettingsPanel({
  accessToken,
  email,
  role,
  onSessionExpired,
}: AccountSettingsPanelProps) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  async function submitPasswordChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setFeedback(null);

    if (newPassword !== confirmPassword) {
      setError("The new password and confirmation do not match.");
      return;
    }

    if (currentPassword === newPassword) {
      setError("Choose a new password that is different from your current one.");
      return;
    }

    setIsSaving(true);
    try {
      await changeAccountPassword(accessToken, {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setFeedback("Your password has been updated successfully.");
    } catch (requestError) {
      if (requestError instanceof AuthApiError && requestError.status === 401) {
        onSessionExpired();
        return;
      }
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not update your password. Please try again.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="account-page-section" aria-labelledby="account-page-title">
      <div className="account-page-heading">
        <p className="section-eyebrow">YOUR PROFILE & SECURITY</p>
        <h1 id="account-page-title" className="account-page-title">
          Account <span className="gradient-heading">settings.</span>
        </h1>
        <p className="account-page-description">
          Review your account information and keep your sign-in credentials up to date.
        </p>
      </div>

      <section className="account-profile-card" aria-labelledby="account-profile-title">
        <div className="account-panel-heading">
          <div>
            <p className="account-panel-eyebrow">PROFILE</p>
            <h2 id="account-profile-title">Account information</h2>
          </div>
          <span className="account-role-label">{role === "admin" ? "Administrator" : "Customer"}</span>
        </div>
        <div className="account-profile-email">
          <span>EMAIL ADDRESS</span>
          <strong>{email}</strong>
        </div>
        <p className="account-profile-note">
          Your email address is used to sign in and identify your bookings.
        </p>
      </section>

      <section className="account-security-card" aria-labelledby="account-security-title">
        <div className="account-panel-heading">
          <div>
            <p className="account-panel-eyebrow">SECURITY</p>
            <h2 id="account-security-title">Change password</h2>
          </div>
          <span className="account-security-icon" aria-hidden="true">⌑</span>
        </div>
        <p className="account-security-description">
          Verify your current password before choosing a replacement. Use at least 8 characters.
        </p>

        {feedback && <p className="account-feedback" role="status">{feedback}</p>}
        {error && <p className="account-error" role="alert">{error}</p>}

        <form className="account-password-form" onSubmit={submitPasswordChange}>
          <label>
            <span>Current password</span>
            <input
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              maxLength={128}
              required
            />
          </label>
          <label>
            <span>New password</span>
            <input
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              minLength={8}
              maxLength={128}
              required
            />
          </label>
          <label>
            <span>Confirm new password</span>
            <input
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              minLength={8}
              maxLength={128}
              required
            />
          </label>
          <div className="account-password-actions">
            <button type="submit" className="account-primary-button" disabled={isSaving}>
              {isSaving ? "Updating password..." : "Update password"}
            </button>
          </div>
        </form>
        <p className="account-security-note">
          Your new password is stored as a secure hash. Your current browser session remains active.
        </p>
      </section>
    </section>
  );
}

export default AccountSettingsPanel;
