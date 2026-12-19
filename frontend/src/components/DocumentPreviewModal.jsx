import { useEffect, useMemo, useState } from "react";
import { api } from "../services/api";

export function DocumentPreviewModal({ documentId, citation = null, onClose }) {
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!documentId) {
      setLoading(false);
      setError("No document selected.");
      return;
    }

    let active = true;
    const loadDocument = async () => {
      setLoading(true);
      setError("");
      try {
        const data = await api.getDocumentContent(documentId);
        if (active) {
          setDoc(data);
        }
      } catch (err) {
        if (active) {
          setError(err.message || "Unable to load this document preview.");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    loadDocument();
    return () => {
      active = false;
    };
  }, [documentId]);

  const matchedPage = useMemo(() => {
    if (!citation || !citation.page_number || !doc || !Array.isArray(doc.pages)) {
      return null;
    }
    return doc.pages.find((page) => page.page_number === Number(citation.page_number)) || null;
  }, [citation, doc]);

  const snippetText = citation?.snippet || matchedPage?.text || "";

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="document-preview-modal"
        onClick={(event) => event.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="Document preview"
      >
        <div className="document-preview-header">
          <div>
            <p className="document-preview-kicker">NexaMind document preview</p>
            <h3>{doc?.filename || citation?.filename || "Document"}</h3>
          </div>
          <button className="close-preview-btn" onClick={onClose} aria-label="Close preview">
            ✕
          </button>
        </div>

        {loading && (
          <div className="document-preview-state">
            <div className="loading-spinner" />
            <p>Loading document preview…</p>
          </div>
        )}

        {!loading && error && (
          <div className="document-preview-state error">
            <p className="document-preview-error">{error}</p>
          </div>
        )}

        {!loading && !error && doc && (
          <>
            <div className="document-preview-meta">
              <span>{doc.file_type?.toUpperCase() || "FILE"}</span>
              <span>{doc.chunk_count} chunk{doc.chunk_count === 1 ? "" : "s"}</span>
              <span>{doc.size_bytes} bytes</span>
            </div>

            {citation && snippetText && (
              <div className="citation-highlight-box">
                <div className="citation-highlight-header">
                  <span>Source used for this answer</span>
                  {citation.page_number ? <span>Page {citation.page_number}</span> : null}
                </div>
                <p>{snippetText}</p>
              </div>
            )}

            <div className="document-preview-text">
              {doc.pages && doc.pages.length > 0 ? (
                doc.pages.map((page, index) => (
                  <div key={`${page.page_number || index}`} className="document-page-block">
                    {page.page_number > 0 && (
                      <div className="page-label">Page {page.page_number}</div>
                    )}
                    <p>{page.text || "No text available for this page."}</p>
                  </div>
                ))
              ) : (
                <p>{doc.text || "No extracted text available for this document."}</p>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
