import { useState, type FormEvent } from "react";
import { loginAccount, registerAccount } from "../../lib/authApi";

export type AuthMode = "login" | "register";

type AuthPanelProps = {
  initialMode: AuthMode;
  onAuthenticated: (token: string) => void;
  onBackToDiscover: () => void;
};

function AuthPanel({
  initialMode,
  onAuthenticated,
  onBackToDiscover,
}: AuthPanelProps) {
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isRegistering = mode === "register";

  function switchMode(nextMode: AuthMode) {
    setMode(nextMode);
    setError(null);
    setNotice(null);
    setPassword("");
    setConfirmPassword("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);

    const normalizedEmail = email.trim().toLowerCase();

    if (isRegistering && password !== confirmPassword) {
      setError("Your passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      if (isRegistering) {
        await registerAccount({ email: normalizedEmail, password });
        setMode("login");
        setPassword("");
        setConfirmPassword("");
        setNotice("Your account has been created. Log in to continue.");
        return;
      }

      const response = await loginAccount({
        email: normalizedEmail,
        password,
      });
      onAuthenticated(response.access_token);
    } catch (submissionError) {
      setError(
        submissionError instanceof Error
          ? submissionError.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="auth-layout" aria-labelledby="auth-title">
      <div className="auth-story">
        <button className="auth-back-link" type="button" onClick={onBackToDiscover}>
          <span aria-hidden="true">←</span> Back to discover
        </button>
        <p className="auth-eyebrow">YOUR NEXT EXPERIENCE STARTS HERE</p>
        <h1 className="auth-story-title">
          Make room for
          <span className="gradient-heading"> moments.</span>
        </h1>
        <p className="auth-story-copy">
          Sign in to continue to your events, or create an account to get started.
        </p>
        <div className="auth-story-decoration" aria-hidden="true">
          <span className="auth-decoration-orbit auth-decoration-orbit-one" />
          <span className="auth-decoration-orbit auth-decoration-orbit-two" />
          <span className="auth-decoration-star">✦</span>
        </div>
      </div>

      <div className="auth-card">
        <div className="auth-card-heading">
          <span className="auth-card-mark" aria-hidden="true">✦</span>
          <p className="auth-card-kicker">EVENT BOOKING</p>
          <h2 id="auth-title">{isRegistering ? "Create your account" : "Welcome back"}</h2>
          <p>
            {isRegistering
              ? "A few details and you’ll be ready to go."
              : "Enter your details to access your account."}
          </p>
        </div>

        <div className="auth-mode-switch" role="group" aria-label="Choose account action">
          <button
            type="button"
            className={mode === "login" ? "is-selected" : ""}
            aria-pressed={mode === "login"}
            onClick={() => switchMode("login")}
          >
            Log in
          </button>
          <button
            type="button"
            className={mode === "register" ? "is-selected" : ""}
            aria-pressed={mode === "register"}
            onClick={() => switchMode("register")}
          >
            Register
          </button>
        </div>

        {notice && <p className="auth-message auth-message-success" role="status">{notice}</p>}
        {error && <p className="auth-message auth-message-error" role="alert">{error}</p>}

        <form className="auth-form" onSubmit={handleSubmit}>
          <label className="auth-field">
            <span>Email address</span>
            <input
              type="email"
              name="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              maxLength={254}
              required
            />
          </label>

          <label className="auth-field">
            <span>Password</span>
            <input
              type="password"
              name="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder={isRegistering ? "At least 8 characters" : "Your password"}
              autoComplete={isRegistering ? "new-password" : "current-password"}
              minLength={isRegistering ? 8 : 1}
              maxLength={128}
              required
            />
          </label>

          {isRegistering && (
            <label className="auth-field">
              <span>Confirm password</span>
              <input
                type="password"
                name="confirmPassword"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                placeholder="Enter your password again"
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
              />
            </label>
          )}

          <button className="auth-submit" type="submit" disabled={isSubmitting}>
            {isSubmitting
              ? "Please wait..."
              : isRegistering
                ? "Create account"
                : "Log in"}
            {!isSubmitting && <span aria-hidden="true">↗</span>}
          </button>
        </form>

        <p className="auth-switch-copy">
          {isRegistering ? "Already have an account?" : "New to Event Booking?"}{" "}
          <button
            type="button"
            onClick={() => switchMode(isRegistering ? "login" : "register")}
          >
            {isRegistering ? "Log in" : "Create an account"}
          </button>
        </p>
        <p className="auth-security-note">
          Your password is sent to the API over the current connection and is never stored in the browser.
        </p>
      </div>
    </section>
  );
}

export default AuthPanel;
