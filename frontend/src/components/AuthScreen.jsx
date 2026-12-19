import { useState } from "react";
import { api } from "../services/api";

export function AuthScreen({ onAuthSuccess }) {
  const [activeTab, setActiveTab] = useState("login"); // "login", "register", "phone", "verify_email", "reset_password"
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [devInfo, setDevInfo] = useState("");

  // Email form state
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");

  // Email verification state
  const [verifyEmail, setVerifyEmail] = useState("");
  const [verifyToken, setVerifyToken] = useState("");

  // Phone OTP form state
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);

  const resetMessages = () => {
    setError("");
    setSuccess("");
    setDevInfo("");
  };

  const handleEmailLogin = async (e) => {
    e.preventDefault();
    if (!email || !password) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.login(email, password);
      onAuthSuccess(data.user);
    } catch (err) {
      setError(err.message);
      if (err.message.toLowerCase().includes("not verified")) {
        setVerifyEmail(email);
        setTimeout(() => setActiveTab("verify_email"), 2000);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleEmailRegister = async (e) => {
    e.preventDefault();
    if (!email || !password) return;
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    setLoading(true);
    resetMessages();
    try {
      const data = await api.registerEmail(email, password, name);
      setSuccess(data.message || "Registration successful! Please check your email for the verification token.");
      setVerifyEmail(email);
      if (data.dev_token) {
        setVerifyToken(data.dev_token);
        setDevInfo("Development Mode: Verification token auto-filled.");
      }
      setTimeout(() => {
        setActiveTab("verify_email");
      }, 1200);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyEmail = async (e) => {
    e.preventDefault();
    if (!verifyEmail || !verifyToken) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.verifyEmail(verifyEmail, verifyToken);
      setSuccess(data.message || "Email verified successfully! You can now log in.");
      setEmail(verifyEmail);
      setTimeout(() => {
        setActiveTab("login");
      }, 1500);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResendEmailVerification = async () => {
    if (!verifyEmail) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.resendVerificationEmail(verifyEmail);
      setSuccess(data.message || "A new verification token has been generated.");
      if (data.dev_token) {
        setVerifyToken(data.dev_token);
        setDevInfo("Development Mode: Fresh verification token auto-filled.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSendOTP = async (e) => {
    e.preventDefault();
    if (!phone) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.sendPhoneOTP(phone);
      setSuccess(data.message || "Verification code sent!");
      if (data.dev_code) {
        setOtp(data.dev_code);
        setDevInfo(`Development Mode: Verification code ${data.dev_code} auto-filled.`);
      }
      setOtpSent(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResendOTP = async () => {
    if (!phone) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.sendPhoneOTP(phone);
      setSuccess(data.message || "New verification code sent!");
      if (data.dev_code) {
        setOtp(data.dev_code);
        setDevInfo(`Development Mode: New verification code ${data.dev_code} auto-filled.`);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOTP = async (e) => {
    e.preventDefault();
    if (!phone || !otp) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.verifyPhoneOTP(phone, otp);
      onAuthSuccess(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = async (e) => {
    e.preventDefault();
    if (!email) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.forgotPassword(email);
      setSuccess(data.message || "If an account exists, a reset link has been sent.");
      if (data.dev_token) {
        setResetToken(data.dev_token);
        setDevInfo("Development Mode: Reset token auto-filled.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!email || !resetToken || !newPassword) return;
    setLoading(true);
    resetMessages();
    try {
      const data = await api.resetPassword(email, resetToken, newPassword);
      setSuccess(data.message || "Password reset successful.");
      setPassword("");
      setNewPassword("");
      setResetToken("");
      setTimeout(() => {
        setActiveTab("login");
      }, 1500);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };


  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        {/* Brand Header */}
        <div className="auth-brand">
          <span className="auth-logo">✦</span>
          <h1 className="auth-title">NexaMind</h1>
          <p className="auth-subtitle">Your Intelligent AI Knowledge Assistant</p>
        </div>

        {/* Tab Switcher */}
        <div className="auth-tabs">
          <button
            className={`auth-tab-btn ${activeTab === "login" ? "active" : ""}`}
            onClick={() => { setActiveTab("login"); resetMessages(); }}
          >
            Sign In
          </button>
          <button
            className={`auth-tab-btn ${activeTab === "register" ? "active" : ""}`}
            onClick={() => { setActiveTab("register"); resetMessages(); }}
          >
            Create Account
          </button>
          <button
            className={`auth-tab-btn ${activeTab === "phone" ? "active" : ""}`}
            onClick={() => { setActiveTab("phone"); resetMessages(); }}
          >
            Phone OTP
          </button>
        </div>

        {/* Status Alerts */}
        {error && (
          <div className="auth-alert error">
            <span>✕ {error}</span>
          </div>
        )}
        {success && (
          <div className="auth-alert success">
            <span>✓ {success}</span>
          </div>
        )}
        {devInfo && (
          <div className="auth-alert info">
            <span>💡 {devInfo}</span>
          </div>
        )}

        {/* TAB 1: EMAIL LOGIN */}
        {activeTab === "login" && (
          <form className="auth-form" onSubmit={handleEmailLogin}>
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input
                type="email"
                className="form-input"
                placeholder="name@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={loading}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Password</label>
              <input
                type="password"
                className="form-input"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                disabled={loading}
              />
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? "Signing In..." : "Sign In with Email"}
            </button>

            <div className="auth-footer-links">
              <span>Need to verify email? </span>
              <button
                type="button"
                className="link-btn"
                onClick={() => { setVerifyEmail(email); setActiveTab("verify_email"); resetMessages(); }}
              >
                Enter Verification Token
              </button>
            </div>

            <div className="auth-footer-links" style={{ marginTop: "-6px" }}>
              <button
                type="button"
                className="link-btn"
                onClick={() => { setActiveTab("reset_password"); resetMessages(); }}
              >
                Forgot Password?
              </button>
            </div>
          </form>
        )}

        {/* TAB 2: EMAIL REGISTER */}
        {activeTab === "register" && (
          <form className="auth-form" onSubmit={handleEmailRegister}>
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input
                type="text"
                className="form-input"
                placeholder="Jane Doe"
                value={name}
                onChange={(e) => setName(e.target.value)}
                disabled={loading}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input
                type="email"
                className="form-input"
                placeholder="name@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={loading}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Password (min. 8 characters)</label>
              <input
                type="password"
                className="form-input"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
                disabled={loading}
              />
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? "Creating Account..." : "Create Account"}
            </button>

            <div className="auth-footer-links">
              <span>Already have an account? </span>
              <button
                type="button"
                className="link-btn"
                onClick={() => { setActiveTab("login"); resetMessages(); }}
              >
                Sign In
              </button>
            </div>
          </form>
        )}

        {/* TAB 3: PHONE OTP */}
        {activeTab === "phone" && (
          <form className="auth-form" onSubmit={otpSent ? handleVerifyOTP : handleSendOTP}>
            <div className="form-group">
              <label className="form-label">Phone Number (with country code)</label>
              <input
                type="tel"
                className="form-input"
                placeholder="+15551234567"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
                disabled={loading || otpSent}
              />
            </div>

            {otpSent && (
              <div className="form-group">
                <label className="form-label">6-Digit Verification Code</label>
                <input
                  type="text"
                  className="form-input otp-input"
                  placeholder="123456"
                  maxLength={6}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                  required
                  disabled={loading}
                  autoFocus
                />
              </div>
            )}

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading
                ? "Processing..."
                : otpSent
                ? "Verify Code & Sign In"
                : "Send Verification Code"}
            </button>

            {otpSent && (
              <div className="auth-footer-links" style={{ display: "flex", justifyContent: "space-between", width: "100%" }}>
                <button
                  type="button"
                  className="link-btn"
                  onClick={() => { setOtpSent(false); setOtp(""); resetMessages(); }}
                >
                  ← Change Phone Number
                </button>
                <button
                  type="button"
                  className="link-btn"
                  onClick={handleResendOTP}
                  disabled={loading}
                >
                  ↻ Resend Code
                </button>
              </div>
            )}
          </form>
        )}

        {/* TAB 4: PASSWORD RESET */}
        {activeTab === "reset_password" && (
          <form className="auth-form" onSubmit={handleForgotPassword}>
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input
                type="email"
                className="form-input"
                placeholder="name@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={loading}
              />
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading || !email}>
              {loading ? "Sending link..." : "Send Reset Link"}
            </button>

            {resetToken && (
              <div className="form-group">
                <label className="form-label">Reset Token</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Paste reset token from email"
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value.trim())}
                  required
                  disabled={loading}
                />
              </div>
            )}

            {(resetToken || devInfo) && (
              <div className="form-group">
                <label className="form-label">New Password</label>
                <input
                  type="password"
                  className="form-input"
                  placeholder="New password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  disabled={loading}
                />
              </div>
            )}

            {(resetToken || devInfo) && (
              <button type="button" className="auth-submit-btn" disabled={loading || !resetToken || !newPassword} onClick={handleResetPassword}>
                {loading ? "Resetting..." : "Reset Password"}
              </button>
            )}

            <div className="auth-footer-links">
              <button
                type="button"
                className="link-btn"
                onClick={() => { setActiveTab("login"); resetMessages(); }}
              >
                ← Back to Sign In
              </button>
            </div>
          </form>
        )}

        {/* TAB 5: VERIFY EMAIL */}
        {activeTab === "verify_email" && (
          <form className="auth-form" onSubmit={handleVerifyEmail}>
            <div className="form-group">
              <label className="form-label">Email Address</label>
              <input
                type="email"
                className="form-input"
                placeholder="name@example.com"
                value={verifyEmail}
                onChange={(e) => setVerifyEmail(e.target.value)}
                required
                disabled={loading}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Verification Token</label>
              <input
                type="text"
                className="form-input"
                placeholder="Paste token received in email"
                value={verifyToken}
                onChange={(e) => setVerifyToken(e.target.value.trim())}
                required
                disabled={loading}
              />
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? "Verifying..." : "Verify Email"}
            </button>

            <div className="auth-footer-links" style={{ display: "flex", justifyContent: "space-between", width: "100%" }}>
              <button
                type="button"
                className="link-btn"
                onClick={() => { setActiveTab("login"); resetMessages(); }}
              >
                ← Back to Sign In
              </button>
              <button
                type="button"
                className="link-btn"
                onClick={handleResendEmailVerification}
                disabled={loading || !verifyEmail}
              >
                ↻ Resend Email
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
