import { useState } from 'react';
import DocumentsTab from './components/DocumentsTab.jsx';
import ConflictsTab from './components/ConflictsTab.jsx';
import ChatTab from './components/ChatTab.jsx';

const tabs = { Documents: DocumentsTab, Conflicts: ConflictsTab, Chat: ChatTab };

export default function App() {
  const [active, setActive] = useState('Documents');
  const View = tabs[active];
  return <main className="shell">
    <header className="top"><div><p className="eyebrow">POLICYCLASH · DOCUMENT REVIEW</p><h1>Find the fine print.</h1><p className="intro">Compare policy language and ask grounded questions.</p></div><span className="status-dot">Local API</span></header>
    <nav className="tabs" aria-label="Main sections" role="tablist">{Object.keys(tabs).map(name => <button key={name} role="tab" aria-selected={active === name} className={active === name ? 'tab active' : 'tab'} onClick={() => setActive(name)}>{name}</button>)}</nav>
    <View />
  </main>;
}
