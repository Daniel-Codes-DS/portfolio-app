const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

// getLang() reads the current language from localStorage (set by LangContext).
// We read it at call-time (not module load) so it reflects the user's current choice.
function getLang() {
  return localStorage.getItem("portfolio_app_lang") || "en";
}

async function request(path, { method = "GET", token, body, isFormData = false } = {}) {
  const headers = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (!isFormData) headers["Content-Type"] = "application/json";
  // Tell the backend which language to use for AI output and error messages
  headers["X-App-Language"] = getLang();
  headers["Accept-Language"] = getLang();

  // Append lang as query param (most reliable method - not affected by CORS/header issues)
  const langParam = path.includes('?') ? `&lang=${getLang()}` : `?lang=${getLang()}`;
  const res = await fetch(`${API_BASE}${path}${langParam}`, {
    method,
    headers,
    body: isFormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    let detail = "";
    try {
      const data = await res.json();
      if (data && typeof data === "object") {
        detail = data.detail || data.message || data.msg || (Object.keys(data).length > 0 ? JSON.stringify(data) : "");
      } else if (typeof data === "string") {
        detail = data;
      }
    } catch {
      /* ignore */
    }
    if (!detail || detail === "{}") {
      detail = res.statusText || `שגיאת תקשורת עם השרת (${res.status}). אנא נסו לרענן שוב.`;
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  listPortfolios: (token) => request("/portfolios", { token }),

  createPortfolio: (token, payload) =>
    request("/portfolios", { method: "POST", token, body: { holdings: [], ...payload } }),

  updatePortfolio: (token, id, payload) =>
    request(`/portfolios/${id}`, { method: "PATCH", token, body: payload }),

  getPortfolio: (token, id) => request(`/portfolios/${id}`, { token }),

  uploadFile: (token, id, file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request(`/portfolios/${id}/upload`, {
      method: "POST",
      token,
      body: formData,
      isFormData: true,
    });
  },

  previewUploadFile: (token, id, file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request(`/portfolios/${id}/upload/preview`, {
      method: "POST",
      token,
      body: formData,
      isFormData: true,
    });
  },

  confirmUploadHoldings: (token, id, holdings) =>
    request(`/portfolios/${id}/upload/confirm`, {
      method: "POST",
      token,
      body: holdings,
    }),

  runAnalysis: (token, id) => request(`/portfolios/${id}/analysis`, { method: "POST", token }),
  getHistory:  (token, id) => request(`/portfolios/${id}/analysis`, { token }),
  getAnalysis: (token, portfolioId, analysisId) =>
    request(`/portfolios/${portfolioId}/analysis/${analysisId}`, { token }),
  getPdfUrl:   (token, portfolioId, analysisId) =>
    request(`/portfolios/${portfolioId}/analysis/${analysisId}/pdf-url`, { token }),

  listRagDocuments: (token, portfolioId) => {
    const qs = portfolioId ? `?portfolio_id=${encodeURIComponent(portfolioId)}` : "";
    return request(`/rag/documents${qs}`, { token });
  },

  uploadRagDocument: (token, file, { portfolioId, ticker, docType = "research", title } = {}) => {
    const formData = new FormData();
    formData.append("file", file);
    if (portfolioId) formData.append("portfolio_id", portfolioId);
    if (ticker) formData.append("ticker", ticker);
    if (docType) formData.append("doc_type", docType);
    if (title) formData.append("title", title);
    return request("/rag/documents", {
      method: "POST",
      token,
      body: formData,
      isFormData: true,
    });
  },

  deleteRagDocument: (token, documentId) =>
    request(`/rag/documents/${documentId}`, { method: "DELETE", token }),

  ragQuery: (token, payload) =>
    request("/rag/query", { method: "POST", token, body: payload }),

  runMlPredictions: (token, portfolioId) =>
    request(`/ml/predict/${portfolioId}`, { method: "POST", token }),

  getMlModelMetrics: (token) => request("/ml/metrics", { token }),
};