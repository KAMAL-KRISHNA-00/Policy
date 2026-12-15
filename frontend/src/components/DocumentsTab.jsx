import { useEffect, useState } from 'react';
import { api } from '../api.js';

const types = ['policy', 'claim_form', 'employer_policy', 'regulation', 'insurer_rule'];

export default function DocumentsTab() {
  const [docs, setDocs] = useState([]), [type, setType] = useState('policy');
  const [busy, setBusy] = useState(false), [loading, setLoading] = useState(true), [error, setError] = useState(''), [message, setMessage] = useState('');
  async function refresh() { setLoading(true); setError(''); try { setDocs(await api.documents()); } catch (e) { setError(e.message); } finally { setLoading(false); } }
  useEffect(() => { refresh(); }, []);
  async function upload(e) {
    const file = e.target.files?.[0]; if (!file) return;
    setBusy(true); setError(''); setMessage('');
    try { const added = await api.upload(file, type); setMessage(`${added.source} uploaded and indexed.`); await refresh(); }
    catch (err) { setError(err.message); } finally { setBusy(false); e.target.value = ''; }
  }
  async function remove(source) { setError(''); try { await api.remove(source); await refresh(); } catch (e) { setError(e.message); } }
  return <section className="panel" aria-labelledby="documents-title">
    <div className="section-heading"><div><p className="eyebrow">YOUR LIBRARY</p><h2 id="documents-title">Documents</h2></div></div>
    <div className="privacy"><strong>Privacy note</strong><p>When you analyze or ask questions, document text is sent to the hosted model provider configured by the API. Upload fictional or appropriately authorized documents.</p></div>
    <div className="upload-row"><label className="field-label" htmlFor="doc-type">Document type</label><select id="doc-type" value={type} onChange={e => setType(e.target.value)}>{types.map(t => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}</select><label className="button primary" htmlFor="pdf-upload">{busy ? 'Uploading…' : 'Choose PDF'}</label><input id="pdf-upload" className="visually-hidden" type="file" accept="application/pdf,.pdf" onChange={upload} disabled={busy} /></div>
    {error && <p className="alert" role="alert">{error}</p>}{message && <p className="success" role="status">{message}</p>}
    <div className="list-head"><h3>Indexed documents</h3><button className="text-button" onClick={refresh} disabled={loading}>Refresh</button></div>
    {loading ? <p className="muted" role="status">Loading documents…</p> : docs.length === 0 ? <div className="empty"><span className="empty-icon">＋</span><h3>No documents yet</h3><p>Upload a PDF to start comparing policy language.</p></div> : <ul className="document-list">{docs.map(doc => <li className="document-row" key={doc.source}><div className="file-icon">PDF</div><div className="doc-info"><strong>{doc.doc_title || doc.source}</strong><span>{doc.doc_type} · {doc.pages ? `${doc.pages} pages` : 'indexed'}</span></div><button className="danger-button" aria-label={`Delete ${doc.source}`} onClick={() => remove(doc.source)}>Delete</button></li>)}</ul>}
  </section>;
}
