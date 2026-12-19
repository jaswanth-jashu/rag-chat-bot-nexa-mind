// Dev server (Vite) talks to the backend on :8000; the built app is served by the backend itself (same origin).
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");

class ApiClient {
  constructor() {
    this.baseUrl = API_BASE_URL;
  }

  getAccessToken() {
    return localStorage.getItem("nexamind_access_token");
  }

  getRefreshToken() {
    return localStorage.getItem("nexamind_refresh_token");
  }

  getUser() {
    const raw = localStorage.getItem("nexamind_user");
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  setSession(tokenData) {
    if (tokenData.access_token) {
      localStorage.setItem("nexamind_access_token", tokenData.access_token);
    }
    if (tokenData.refresh_token) {
      localStorage.setItem("nexamind_refresh_token", tokenData.refresh_token);
    }
    if (tokenData.user) {
      localStorage.setItem("nexamind_user", JSON.stringify(tokenData.user));
    }
  }

  clearSession() {
    localStorage.removeItem("nexamind_access_token");
    localStorage.removeItem("nexamind_refresh_token");
    localStorage.removeItem("nexamind_user");
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const headers = {
      ...(options.headers || {})
    };

    // Attach Bearer token if present and not explicitly omitted
    const token = this.getAccessToken();
    if (token && !headers["Authorization"]) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    let response;
    try {
      response = await fetch(url, { ...options, headers });
    } catch (err) {
      throw new Error(`Network error connecting to backend: ${err.message}`);
    }

    // Handle 401 and attempt automatic token refresh
    if (response.status === 401 && !options._retry && this.getRefreshToken()) {
      const refreshed = await this.refreshToken();
      if (refreshed) {
        options._retry = true;
        headers["Authorization"] = `Bearer ${this.getAccessToken()}`;
        return fetch(url, { ...options, headers }).then(r => this._handleResponse(r));
      } else {
        this.clearSession();
        window.dispatchEvent(new Event("nexamind_auth_expired"));
      }
    }

    return this._handleResponse(response);
  }

  async _handleResponse(response) {
    const contentType = response.headers.get("content-type") || "";
    let data = null;
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = { message: await response.text() };
    }

    if (!response.ok) {
      const errorMsg = data?.detail || data?.message || `Request failed with status ${response.status}`;
      throw new Error(errorMsg);
    }

    return data;
  }

  async refreshToken() {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) return false;

    try {
      const res = await fetch(`${this.baseUrl}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken })
      });

      if (!res.ok) return false;

      const data = await res.json();
      this.setSession(data);
      return true;
    } catch {
      return false;
    }
  }

  // --- Auth Endpoints ---
  async registerEmail(email, password, name) {
    return this.request("/api/v1/auth/register/email", {
      method: "POST",
      body: JSON.stringify({ email, password, name })
    });
  }

  async verifyEmail(email, token) {
    return this.request("/api/v1/auth/verify/email", {
      method: "POST",
      body: JSON.stringify({ email, token })
    });
  }

  async resendVerificationEmail(email) {
    return this.request("/api/v1/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email })
    });
  }


  async sendPhoneOTP(phone, name) {
    return this.request("/api/v1/auth/send-otp", {
      method: "POST",
      body: JSON.stringify({ phone, name })
    });
  }

  async verifyPhoneOTP(phone, otp) {
    const data = await this.request("/api/v1/auth/verify-otp", {
      method: "POST",
      body: JSON.stringify({ phone, otp })
    });
    this.setSession(data);
    return data;
  }

  async login(email, password) {
    const data = await this.request("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password })
    });
    this.setSession(data);
    return data;
  }

  async forgotPassword(email) {
    return this.request("/api/v1/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email })
    });
  }

  async resetPassword(email, token, newPassword) {
    return this.request("/api/v1/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ email, token, new_password: newPassword })
    });
  }

  async logout() {
    const refreshToken = this.getRefreshToken();
    if (refreshToken) {
      try {
        await this.request("/api/v1/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refreshToken })
        });
      } catch (e) {
        console.warn("Logout notification error:", e);
      }
    }
    this.clearSession();
  }

  async getMe() {
    const data = await this.request("/api/v1/auth/me");
    localStorage.setItem("nexamind_user", JSON.stringify(data));
    return data;
  }

  async updateProfile(updates) {
    const data = await this.request("/api/v1/auth/me", {
      method: "PATCH",
      body: JSON.stringify(updates)
    });
    localStorage.setItem("nexamind_user", JSON.stringify(data));
    return data;
  }

  // --- Document Endpoints ---
  async getDocuments() {
    return this.request("/api/v1/documents");
  }

  async getDocumentContent(documentId) {
    return this.request(`/api/v1/documents/${documentId}/content`);
  }

  async uploadDocument(file) {
    const formData = new FormData();
    formData.append("file", file);
    return this.request("/api/v1/documents/upload", {
      method: "POST",
      body: formData
    });
  }

  async deleteDocument(documentId) {
    return this.request(`/api/v1/documents/${documentId}`, {
      method: "DELETE"
    });
  }

  // --- Conversation Endpoints ---
  async getConversations() {
    return this.request("/api/v1/conversations");
  }

  async createConversation(title = "New Conversation") {
    return this.request("/api/v1/conversations", {
      method: "POST",
      body: JSON.stringify({ title })
    });
  }

  async getConversation(id) {
    return this.request(`/api/v1/conversations/${id}`);
  }

  async updateConversation(id, title) {
    return this.request(`/api/v1/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ title })
    });
  }

  async deleteConversation(id) {
    return this.request(`/api/v1/conversations/${id}`, {
      method: "DELETE"
    });
  }

  // --- Chat Endpoints ---
  async sendChat(question, conversationId) {
    return this.request("/api/v1/chat", {
      method: "POST",
      body: JSON.stringify({
        question,
        conversation_id: conversationId
      })
    });
  }
}

export const api = new ApiClient();
