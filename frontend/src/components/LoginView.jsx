import React, { useEffect, useState } from "react";
import { API_BASE_URL } from "../services/api";
import InteractiveDotsBackground from "./common/InteractiveDotsBackground";
import ThemeToggleButton from "./common/ThemeToggleButton";

export default function LoginView({
  onSignIn,
  isDarkMode = false,
  onToggleDarkMode,
}) {
  const [mode, setMode] = useState("login"); // 'login' | 'signup'
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [infoMsg, setInfoMsg] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    // Warm up the backend while the user types credentials
    fetch(`${API_BASE_URL}/api/health`, {
      method: "GET",
      signal: controller.signal,
    }).catch(() => {
      // Ignore silent wake-up errors
    });
    return () => controller.abort();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setInfoMsg("");
    setIsLoading(true);

    const endpoint =
      mode === "signup" ? "/api/auth/signup" : "/api/auth/login";

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 45000);

    try {
      const res = await fetch(`${API_BASE_URL}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim(),
          password,
          display_name: mode === "signup" ? displayName.trim() : undefined,
        }),
        signal: controller.signal,
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Authentication failed.");
      }

      if (data.requires_email_confirmation || !data.access_token) {
        setInfoMsg(
          "Account created! Please check your email inbox to confirm your address before signing in."
        );
        setMode("login");
        return;
      }

      onSignIn({
        accessToken: data.access_token,
        user: data.user,
        profile: data.profile,
        rememberMe,
      });
    } catch (err) {
      setErrorMsg(
        err.name === "AbortError"
          ? "Authentication timed out. Please try again in a few seconds."
          : err.message ||
              `Could not connect to backend at ${API_BASE_URL}.`
      );
    } finally {
      clearTimeout(timeoutId);
      setIsLoading(false);
    }
  };

  return (
    <div className="relative overflow-hidden bg-surface-container-lowest font-body-md text-on-surface antialiased min-h-screen flex flex-col justify-between selection:bg-primary-fixed selection:text-on-primary-fixed">
      <InteractiveDotsBackground />
      {/* Header */}
      <header className="relative w-full bg-surface-container-lowest/80 backdrop-blur-xl z-20">
        <div className="max-w-7xl mx-auto px-6 lg:px-12 py-4 sm:py-0 sm:h-20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 sm:gap-0">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-primary-container flex items-center justify-center text-on-primary shadow-[0_2px_12px_rgba(96,99,238,0.25)]">
              <span className="material-symbols-outlined text-[20px]">
                edit_note
              </span>
            </div>
            <div className="flex flex-col">
              <span className="font-headline-sm text-headline-sm text-on-surface font-medium leading-none tracking-tight">
                Lumina Write
              </span>
              <span className="font-label-sm text-label-sm text-on-surface-variant font-medium tracking-wider uppercase mt-0.5">
                Editorial AI
              </span>
            </div>
          </div>

          <div className="flex items-center gap-6">
            <span className="font-label-lg text-label-lg text-on-surface-variant flex items-center gap-1.5">
              <span className="material-symbols-outlined text-[18px]">
                help_outline
              </span>
              <span>CEFR A1 – C2 Writing Lab</span>
            </span>
          </div>
        </div>
      </header>

      {/* Main Dual Panel Container */}
      <main className="relative z-10 flex-1 flex flex-col items-center justify-center px-4 sm:px-6 py-8">
        <div className="relative w-full max-w-lg mx-auto my-auto">
          {/* Ambient Atmospheric Glows */}
          <div className="absolute -top-16 -left-20 w-96 h-96 bg-primary-fixed/40 rounded-full blur-3xl pointer-events-none -z-10"></div>
          <div className="absolute -bottom-16 -right-20 w-96 h-96 bg-secondary-fixed/40 rounded-full blur-3xl pointer-events-none -z-10"></div>

          <div className="w-full grid grid-cols-1 rounded-xl bg-surface border border-outline-variant/30 shadow-[0_20px_50px_rgba(70,72,212,0.09)] overflow-hidden">
            {/* Sign-In Form */}
            <div className="w-full p-8 lg:p-10 flex flex-col justify-center bg-surface-container-lowest">
              <div className="max-w-md w-full mx-auto flex flex-col gap-5">
                {/* Heading */}
                <div className="flex flex-col gap-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="w-2 h-2 rounded-full bg-primary animate-pulse"></span>
                    <span className="font-label-sm text-label-sm uppercase tracking-wider text-primary font-semibold">
                      Scholarly Workspace
                    </span>
                  </div>
                  <h1 className="font-headline-lg text-headline-lg text-on-surface font-medium tracking-tight">
                    {mode === "signup" ? "Create your account" : "Welcome back"}
                  </h1>
                  <p className="font-body-md text-body-md text-on-surface-variant">
                    {mode === "signup"
                      ? "Register to save your writing progress, journal entries, and AI evaluations."
                      : "Sign in to enter your Writing Lab & AI evaluation dashboard."}
                  </p>
                </div>

                {errorMsg && (
                  <div className="p-3 rounded-lg bg-error-container text-on-error-container font-body-sm text-body-sm flex items-center gap-2">
                    <span className="material-symbols-outlined text-[18px] text-error">
                      error
                    </span>
                    <span>{errorMsg}</span>
                  </div>
                )}

                {infoMsg && (
                  <div className="p-3 rounded-lg bg-tertiary-container/15 text-tertiary font-body-sm text-body-sm flex items-center gap-2">
                    <span className="material-symbols-outlined text-[18px]">
                      mark_email_read
                    </span>
                    <span>{infoMsg}</span>
                  </div>
                )}

                {/* Form */}
                <form className="flex flex-col gap-4" onSubmit={handleSubmit}>
                  {mode === "signup" && (
                    <div className="flex flex-col gap-1.5">
                      <label
                        className="font-label-md text-label-md text-on-surface font-semibold"
                        htmlFor="display-name"
                      >
                        Full Name
                      </label>
                      <div className="relative flex items-center">
                        <span className="material-symbols-outlined absolute left-3.5 text-[20px] text-outline pointer-events-none">
                          person
                        </span>
                        <input
                          id="display-name"
                          type="text"
                          required
                          value={displayName}
                          onChange={(e) => setDisplayName(e.target.value)}
                          placeholder="Your name"
                          className="w-full pl-11 pr-4 py-2.5 rounded-lg bg-surface-container-low text-on-surface placeholder:text-on-surface-variant/50 font-body-md text-body-md focus:bg-surface-container-lowest focus:outline-none focus:ring-2 focus:ring-primary shadow-sm transition-all"
                        />
                      </div>
                    </div>
                  )}

                  {/* Email Input */}
                  <div className="flex flex-col gap-1.5">
                    <label
                      className="font-label-md text-label-md text-on-surface font-semibold flex items-center justify-between"
                      htmlFor="email"
                    >
                      <span>Email Address</span>
                      <span className="font-label-sm text-label-sm text-on-surface-variant font-normal">
                        Account Login
                      </span>
                    </label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined absolute left-3.5 text-[20px] text-outline pointer-events-none">
                        mail
                      </span>
                      <input
                        id="email"
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="name@university.edu"
                        className="w-full pl-11 pr-4 py-2.5 rounded-lg bg-surface-container-low text-on-surface placeholder:text-on-surface-variant/50 font-body-md text-body-md focus:bg-surface-container-lowest focus:outline-none focus:ring-2 focus:ring-primary shadow-sm transition-all"
                      />
                    </div>
                  </div>

                  {/* Password Input */}
                  <div className="flex flex-col gap-1.5">
                    <div className="flex items-center justify-between">
                      <label
                        className="font-label-md text-label-md text-on-surface font-semibold"
                        htmlFor="password"
                      >
                        Password
                      </label>
                      {mode === "signup" && (
                        <span className="font-label-sm text-label-sm text-on-surface-variant">
                          Min 6 characters
                        </span>
                      )}
                    </div>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined absolute left-3.5 text-[20px] text-outline pointer-events-none">
                        lock
                      </span>
                      <input
                        id="password"
                        type={showPassword ? "text" : "password"}
                        required
                        minLength={6}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full pl-11 pr-11 py-2.5 rounded-lg bg-surface-container-low text-on-surface placeholder:text-on-surface-variant/50 font-body-md text-body-md focus:bg-surface-container-lowest focus:outline-none focus:ring-2 focus:ring-primary shadow-sm transition-all"
                      />
                      <button
                        type="button"
                        aria-label="Toggle password visibility"
                        onClick={() => setShowPassword((prev) => !prev)}
                        className="absolute right-3 text-outline hover:text-on-surface p-1 rounded transition-colors flex items-center justify-center cursor-pointer"
                      >
                        <span className="material-symbols-outlined text-[20px]">
                          {showPassword ? "visibility_off" : "visibility"}
                        </span>
                      </button>
                    </div>
                  </div>

                  {/* Remember Me */}
                  <div className="flex items-center justify-between mt-1">
                    <label className="flex items-center gap-2 cursor-pointer select-none">
                      <input
                        type="checkbox"
                        checked={rememberMe}
                        onChange={(e) => setRememberMe(e.target.checked)}
                        className="w-4 h-4 rounded text-primary focus:ring-primary focus:ring-offset-0 bg-surface-container cursor-pointer accent-primary"
                      />
                      <span className="font-body-sm text-body-sm text-on-surface-variant">
                        Keep me signed in
                      </span>
                    </label>
                  </div>

                  {/* Primary Submit Action */}
                  <button
                    type="submit"
                    disabled={isLoading}
                    className="w-full mt-2 py-3 px-6 rounded-lg bg-primary hover:bg-secondary disabled:opacity-60 text-on-primary font-label-lg text-label-lg shadow-md hover:shadow-lg transition-all flex items-center justify-center gap-2 group cursor-pointer"
                  >
                    <span>
                      {isLoading
                        ? "Authenticating..."
                        : mode === "signup"
                          ? "Create Account & Enter Lab"
                          : "Sign In to Writing Lab"}
                    </span>
                    <span className="material-symbols-outlined text-[18px] transition-transform group-hover:translate-x-1">
                      arrow_forward
                    </span>
                  </button>
                </form>

                {/* Toggle Sign In / Sign Up (kept commented out while accounts are managed manually)
                <div className="text-center pt-1">
                  <p className="font-body-sm text-body-sm text-on-surface-variant">
                    {mode === "signup"
                      ? "Already have an account? "
                      : "Don't have an account? "}
                    <button
                      type="button"
                      onClick={() => {
                        setMode((prev) =>
                          prev === "login" ? "signup" : "login"
                        );
                        setErrorMsg("");
                        setInfoMsg("");
                      }}
                      className="text-primary font-semibold hover:underline cursor-pointer"
                    >
                      {mode === "signup" ? "Sign in" : "Create an account"}
                    </button>
                  </p>
                </div>
                */}
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-10 w-full py-6">
        <div className="max-w-7xl mx-auto px-6 lg:px-12 flex flex-col sm:flex-row items-center justify-between gap-4 text-on-surface-variant font-label-md text-label-md">
          <p>© 2026 Lumina Write. Crafted for English writing mastery.</p>
          <div className="flex items-center gap-6">
            <span>Privacy Policy</span>
            <span>Terms of Service</span>
          </div>
        </div>
      </footer>

      {onToggleDarkMode && (
        <ThemeToggleButton
          isDarkMode={isDarkMode}
          onToggle={onToggleDarkMode}
          className="fixed bottom-5 left-5 z-30 p-2.5 rounded-xl bg-surface-container-lowest/90 backdrop-blur-md text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high shadow-md border border-outline-variant/40 transition-all cursor-pointer"
        />
      )}
    </div>
  );
}
