import React, { useEffect, useState } from "react";
import axios from "axios";
import "./App.css";

const API_BASE_URL = "http://127.0.0.1:8000";

function getStringProp(element, propName) {
  return (
    element.querySelector(`:scope > stringProp[name="${propName}"]`)?.textContent?.trim() || ""
  );
}

function extractContentTypeFromSampler(sampler) {
  const samplerTree = sampler.nextElementSibling;
  if (!samplerTree || samplerTree.tagName !== "hashTree") {
    return "";
  }

  const headers = samplerTree.querySelectorAll("HeaderManager elementProp");
  for (const header of headers) {
    const name = header.querySelector('stringProp[name="Header.name"]')?.textContent?.trim();
    if (name === "Content-Type") {
      return header.querySelector('stringProp[name="Header.value"]')?.textContent?.trim() || "";
    }
  }

  return "";
}

function analyzeJmxContent(content) {
  if (!content?.trim()) {
    return [];
  }

  const parser = new DOMParser();
  const doc = parser.parseFromString(content, "application/xml");

  if (doc.querySelector("parsererror")) {
    return [];
  }

  return Array.from(doc.querySelectorAll("HTTPSamplerProxy")).map((sampler) => ({
    api_title: sampler.getAttribute("testname") || "-",
    method: getStringProp(sampler, "HTTPSampler.method") || "-",
    domain: getStringProp(sampler, "HTTPSampler.domain") || "-",
    port: getStringProp(sampler, "HTTPSampler.port") || "-",
    protocol: getStringProp(sampler, "HTTPSampler.protocol") || "-",
    path: getStringProp(sampler, "HTTPSampler.path") || "-",
    content_type: extractContentTypeFromSampler(sampler) || "-",
    sheet_name: "JMX",
  }));
}

const translations = {
  fr: {
    navLabel: "Navigation principale",
    history: "Historique",
    searchByName: "Rechercher par nom d'écran",
    clear: "Effacer",
    loading: "Chargement...",
    noHistory: "Aucun historique",
    download: "Télécharger",
    edit: "Modifier",
    delete: "Supprimer",
    uploadFile: "Joindre fichier",
    send: "Envoyer",
    generating: "...",
    mainTitle: "Générateur JMX",
    mainText:
      "Importez le cahier de charge Excel ou CSV, puis lancez la génération. Les fichiers générés apparaissent automatiquement dans l'historique.",
    editJmx: "Modifier le fichier JMX",
    saving: "Sauvegarde...",
    save: "Enregistrer",
    close: "Fermer",
    analysisResult: "Résultat d'analyse",
    detectedApis: "APIs détectées",
    noData: "Aucune donnée affichée.",
    title: "Titre",
    method: "Méthode",
    source: "Source",
    selectFile: "Veuillez sélectionner un fichier .xlsx, .xlsm ou .csv avant de lancer la génération.",
    historyLoadError: "Impossible de charger l'historique.",
    generationSuccess: "Fichier JMX généré avec succès.",
    generatedFiles: "Fichiers générés",
    generationError: "Une erreur est survenue lors de la génération du fichier JMX.",
    jmxLoadError: "Impossible de charger le fichier JMX.",
    jmxSaveSuccess: "Fichier JMX modifié avec succès.",
    jmxSaveError: "Impossible d'enregistrer le fichier JMX.",
    deleteConfirm: "Supprimer cet historique ?",
    deleteSuccess: "Historique supprimé avec succès.",
    deleteError: "Impossible de supprimer l'historique.",
    languageButton: "FR",
  },
  en: {
    navLabel: "Main navigation",
    history: "History",
    searchByName: "Search by screen name",
    clear: "Clear",
    loading: "Loading...",
    noHistory: "No history",
    download: "Download",
    edit: "Edit",
    delete: "Delete",
    uploadFile: "Upload File",
    send: "Send",
    generating: "...",
    mainTitle: "JMX Generator",
    mainText:
      "Import the Excel or CSV specification file, then start generation. Generated files appear automatically in the history.",
    editJmx: "Edit JMX file",
    saving: "Saving...",
    save: "Save",
    close: "Close",
    analysisResult: "Analysis result",
    detectedApis: "Detected APIs",
    noData: "No data displayed.",
    title: "Title",
    method: "Method",
    source: "Source",
    selectFile: "Please select a .xlsx, .xlsm or .csv file before starting generation.",
    historyLoadError: "Unable to load history.",
    generationSuccess: "JMX file generated successfully.",
    generatedFiles: "Generated files",
    generationError: "An error occurred while generating the JMX file.",
    jmxLoadError: "Unable to load the JMX file.",
    jmxSaveSuccess: "JMX file updated successfully.",
    jmxSaveError: "Unable to save the JMX file.",
    deleteConfirm: "Delete this history item?",
    deleteSuccess: "History item deleted successfully.",
    deleteError: "Unable to delete history item.",
    languageButton: "EN",
  },
};

function App() {
  const [file, setFile] = useState(null);
  const [message, setMessage] = useState("");
  const [downloadUrl, setDownloadUrl] = useState("");
  const [generatedFiles, setGeneratedFiles] = useState([]);
  const [apisCount, setApisCount] = useState(0);
  const [apis, setApis] = useState([]);
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [editorLoading, setEditorLoading] = useState(false);
  const [statusType, setStatusType] = useState("");
  const [payloadFormat, setPayloadFormat] = useState("json");
  const [history, setHistory] = useState([]);
  const [filters, setFilters] = useState({ name: "", date: "" });
  const [theme, setTheme] = useState("day");
  const [language, setLanguage] = useState("fr");
  const [editor, setEditor] = useState({
    historyId: null,
    title: "",
    content: "",
  });

  const t = translations[language];

  const fetchHistory = async (nextFilters = filters) => {
    try {
      setHistoryLoading(true);
      const res = await axios.get(`${API_BASE_URL}/api/history/`, {
        params: {
          name: nextFilters.name || undefined,
          date: nextFilters.date || undefined,
        },
      });
      setHistory(res.data.results || []);
    } catch (error) {
      setMessage(error.response?.data?.error || t.historyLoadError);
      setStatusType("error");
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleGenerate = async () => {
    if (!file) {
      setMessage(t.selectFile);
      setStatusType("error");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("payload_format", payloadFormat);

    try {
      setLoading(true);
      setMessage("");
      setDownloadUrl("");
      setGeneratedFiles([]);
      setApis([]);
      setApisCount(0);
      setStatusType("");

      const res = await axios.post(`${API_BASE_URL}/api/generate-jmx/`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      setMessage(t.generationSuccess);
      setDownloadUrl(`${API_BASE_URL}${res.data.download_url}`);
      setGeneratedFiles(res.data.generated_files || []);
      setApisCount(res.data.apis_count || 0);
      setApis(res.data.apis || []);
      setStatusType("success");
      fetchHistory();
    } catch (error) {
      setDownloadUrl("");
      setGeneratedFiles([]);
      setApisCount(0);
      setApis([]);
      setMessage(error.response?.data?.error || t.generationError);
      setStatusType("error");
    } finally {
      setLoading(false);
    }
  };

  const handleFilterChange = (field, value) => {
    const nextFilters = { ...filters, [field]: value };
    setFilters(nextFilters);
    fetchHistory(nextFilters);
  };

  const clearFilters = () => {
    const nextFilters = { name: "", date: "" };
    setFilters(nextFilters);
    fetchHistory(nextFilters);
  };

  const handleEditHistory = async (item) => {
    try {
      setEditorLoading(true);
      const res = await axios.get(`${API_BASE_URL}/api/history/${item.id}/jmx/`);
      setEditor({
        historyId: item.id,
        title: item.jmx_filename || item.name,
        content: res.data.content || "",
      });
      const detectedApis = analyzeJmxContent(res.data.content || "");
      setApis(detectedApis);
      setApisCount(detectedApis.length);
      setMessage("");
      setStatusType("");
    } catch (error) {
      setMessage(error.response?.data?.error || t.jmxLoadError);
      setStatusType("error");
    } finally {
      setEditorLoading(false);
    }
  };

  const handleSaveJmx = async () => {
    if (!editor.historyId) {
      return;
    }

    try {
      setEditorLoading(true);
      await axios.put(`${API_BASE_URL}/api/history/${editor.historyId}/jmx/`, {
        content: editor.content,
      });
      const detectedApis = analyzeJmxContent(editor.content);
      setApis(detectedApis);
      setApisCount(detectedApis.length);
      setMessage(t.jmxSaveSuccess);
      setStatusType("success");
      fetchHistory();
    } catch (error) {
      setMessage(error.response?.data?.error || t.jmxSaveError);
      setStatusType("error");
    } finally {
      setEditorLoading(false);
    }
  };

  const handleDeleteHistory = async (id) => {
    const confirmed = window.confirm(t.deleteConfirm);
    if (!confirmed) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/history/${id}/`);
      setMessage(t.deleteSuccess);
      setStatusType("success");
      if (editor.historyId === id) {
        setEditor({ historyId: null, title: "", content: "" });
      }
      fetchHistory();
    } catch (error) {
      setMessage(error.response?.data?.error || t.deleteError);
      setStatusType("error");
    }
  };

  const formatDate = (value) => {
    if (!value) {
      return "-";
    }
    return new Date(value).toLocaleString(language === "fr" ? "fr-FR" : "en-US");
  };

  const resolveDownloadUrl = (url) => {
    if (!url) {
      return "";
    }
    return url.startsWith("http") ? url : `${API_BASE_URL}${url}`;
  };

  return (
    <div className="app-shell" data-theme={theme}>
      <header className="topbar">
        <button className="brand" type="button" onClick={() => window.location.reload()}>
          <span className="brand-text">HPS</span>
          <span className="brand-mark" />
        </button>
        <nav className="main-nav" aria-label={t.navLabel}>
          <button className="nav-item" type="button">GUI</button>
          <button className="nav-item active" type="button">API</button>
        </nav>
        <div className="top-actions">
          <button
            className="round-toggle"
            type="button"
            onClick={() => setTheme(theme === "day" ? "night" : "day")}
            title={theme === "day" ? "Night mode" : "Day mode"}
          >
            {theme === "day" ? (
              <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                <path d="M21 12.8A8.5 8.5 0 0 1 11.2 3 7 7 0 1 0 21 12.8z" />
              </svg>
            ) : (
              <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2" />
                <path d="M12 20v2" />
                <path d="m4.93 4.93 1.41 1.41" />
                <path d="m17.66 17.66 1.41 1.41" />
                <path d="M2 12h2" />
                <path d="M20 12h2" />
                <path d="m6.34 17.66-1.41 1.41" />
                <path d="m19.07 4.93-1.41 1.41" />
              </svg>
            )}
          </button>
          <button
            className="language-toggle"
            type="button"
            onClick={() => setLanguage(language === "fr" ? "en" : "fr")}
          >
            {t.languageButton} <span>⌄</span>
          </button>
        </div>
      </header>

      <div className="workspace">
        <aside className="history-panel">
          <div className="panel-head">
            <h1>{t.history}</h1>
            <span>{history.length}</span>
          </div>

          <div className="history-filters">
            <input
              type="search"
              placeholder={t.searchByName}
              value={filters.name}
              onChange={(e) => handleFilterChange("name", e.target.value)}
            />
            <input
              type="date"
              value={filters.date}
              onChange={(e) => handleFilterChange("date", e.target.value)}
            />
            <button className="ghost-btn" onClick={clearFilters} type="button">
              {t.clear}
            </button>
          </div>

          {historyLoading ? (
            <div className="empty-panel">{t.loading}</div>
          ) : history.length === 0 ? (
            <div className="empty-panel">{t.noHistory}</div>
          ) : (
            <div className="history-list">
              {history.map((item) => (
                <article className="history-item" key={item.id}>
                  <div className="history-meta">
                    <h2>{item.name || "-"}</h2>
                    <p>{formatDate(item.created_at)}</p>
                    <span>{item.jmx_filename || "-"}</span>
                    {item.generated_files?.length > 1 && (
                      <div className="history-files">
                        {item.generated_files.map((fileItem, fileIndex) => (
                          <a
                            key={`${fileItem.filename}-${fileIndex}`}
                            href={resolveDownloadUrl(fileItem.download_url)}
                            download
                          >
                            {fileItem.filename}
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="history-actions">
                    {item.download_url && (
                      <a className="mini-action action-download" href={resolveDownloadUrl(item.download_url)} download>
                        {t.download}
                      </a>
                    )}
                    <button className="mini-action action-edit" type="button" onClick={() => handleEditHistory(item)}>
                      {t.edit}
                    </button>
                    <button className="mini-action danger" type="button" onClick={() => handleDeleteHistory(item.id)}>
                      {t.delete}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </aside>

        <main className="main-panel">
          <section className="toolbar-card">
            <select value={payloadFormat} onChange={(e) => setPayloadFormat(e.target.value)}>
              <option value="json">JSON</option>
              <option value="xml">XML</option>
            </select>

            <label className="upload-control">
              <span className="attach-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" focusable="false">
                  <path d="M14 2H7a3 3 0 0 0-3 3v14a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3V8z" />
                  <path d="M14 2v6h6" />
                  <path d="M9.5 15.5 14 11a2.1 2.1 0 0 1 3 3l-5.2 5.2a3.2 3.2 0 0 1-4.5-4.5l5-5" />
                </svg>
              </span>
              <span>{file ? file.name : t.uploadFile}</span>
              <input
                type="file"
                accept=".xlsx,.xlsm,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                onChange={(e) => setFile(e.target.files[0])}
                hidden
              />
            </label>

            <button className="send-btn" onClick={handleGenerate} disabled={loading} type="button">
              {loading ? t.generating : t.send}
            </button>

            {downloadUrl && (
              <a className="clear-btn" href={downloadUrl} download>
                {t.download}
              </a>
            )}
          </section>

          {message && (
            <div className={`status-banner ${statusType === "success" ? "success" : "error"}`}>
              {message}
            </div>
          )}

          {generatedFiles.length > 0 && (
            <section className="generated-files">
              <h2>{t.generatedFiles}</h2>
              <div className="generated-file-list">
                {generatedFiles.map((item, index) => (
                  <a
                    key={`${item.filename}-${index}`}
                    className={`generated-file-link ${item.type === "performance" ? "perf" : ""}`}
                    href={resolveDownloadUrl(item.download_url)}
                    download
                  >
                    <span>{item.type === "performance" ? "Performance" : "Automation"}</span>
                    <strong>{item.filename}</strong>
                  </a>
                ))}
              </div>
            </section>
          )}

          <section className="work-surface">
            {editor.historyId ? (
              <div className="editor-zone">
                <div className="section-title">
                  <div>
                    <h2>{t.editJmx}</h2>
                    <p>{editor.title}</p>
                  </div>
                  <div className="editor-actions">
                    <button className="send-btn compact" onClick={handleSaveJmx} disabled={editorLoading} type="button">
                      {editorLoading ? t.saving : t.save}
                    </button>
                    <button
                      className="clear-btn compact"
                      onClick={() => setEditor({ historyId: null, title: "", content: "" })}
                      disabled={editorLoading}
                      type="button"
                    >
                      {t.close}
                    </button>
                  </div>
                </div>
                <textarea
                  className="jmx-editor"
                  value={editor.content}
                  onChange={(e) => {
                    const nextContent = e.target.value;
                    setEditor({ ...editor, content: nextContent });
                    const detectedApis = analyzeJmxContent(nextContent);
                    setApis(detectedApis);
                    setApisCount(detectedApis.length);
                  }}
                  spellCheck="false"
                />
              </div>
            ) : (
              <div className="placeholder-zone">
                <h2>{t.mainTitle}</h2>
                <p>{t.mainText}</p>
              </div>
            )}
          </section>

          <section className="results-panel">
            <div className="section-title">
              <div>
                <h2>{t.analysisResult}</h2>
                <p>{t.detectedApis} : <strong>{apisCount}</strong></p>
              </div>
            </div>

            {apis.length === 0 ? (
              <div className="empty-results">{t.noData}</div>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>{t.title}</th>
                      <th>{t.method}</th>
                      <th>Host</th>
                      <th>Port</th>
                      <th>Protocol</th>
                      <th>Path</th>
                      <th>Content-Type</th>
                      <th>{t.source}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {apis.map((api, index) => (
                      <tr key={index}>
                        <td>{api.api_title || "-"}</td>
                        <td>{api.method || "-"}</td>
                        <td>{api.domain || "-"}</td>
                        <td>{api.port || "-"}</td>
                        <td>{api.protocol || "-"}</td>
                        <td>{api.path || "-"}</td>
                        <td>{api.content_type || "-"}</td>
                        <td>{api.sheet_name || "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}

export default App;
