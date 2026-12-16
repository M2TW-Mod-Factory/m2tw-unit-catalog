import React, { useEffect, useMemo, useState } from 'react';
import Layout from '@theme/Layout';
import useBaseUrl from '@docusaurus/useBaseUrl';

const PAGE_SIZE = 36;

function CopyBtn({ label, value }) {
  const [copied, setCopied] = useState(false);
  if (!value) return null;
  const onCopy = () => {
    navigator.clipboard?.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 1200);
  };
  return (
    <button type="button" className="codex-copy-btn" onClick={onCopy} title={value}>
      {copied ? `Copied ${label}!` : `${label}: ${value.length > 16 ? value.slice(0, 12) + '…' : value}`}
    </button>
  );
}

export default function CodexPage() {
  const manifestUrl = useBaseUrl('/data/manifest.json');
  const dataPrefix = useBaseUrl('/data/');
  const imgPrefix = useBaseUrl('/images/');

  const [manifest, setManifest] = useState([]);
  const [cat, setCat] = useState('01_female');
  const [meshes, setMeshes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  const [modFilter, setModFilter] = useState('');
  const [page, setPage] = useState(1);
  const [selectedMesh, setSelectedMesh] = useState(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const c = params.get('cat');
    const q = params.get('q');
    if (c) setCat(c);
    if (q) setQuery(q);
    fetch(manifestUrl)
      .then((r) => r.json())
      .then(setManifest)
      .catch(() => {});
  }, [manifestUrl]);

  useEffect(() => {
    setLoading(true);
    setPage(1);
    setModFilter('');
    fetch(`${dataPrefix}${cat}.json`)
      .then((r) => r.json())
      .then((data) => {
        setMeshes(data);
        setLoading(false);
        const params = new URLSearchParams(window.location.search);
        const m8 = params.get('mesh');
        const code = params.get('code');
        if (m8) {
          const found = data.find((m) => m.m8 === m8);
          if (found) setSelectedMesh(found);
        } else if (code) {
          const found = data.find((m) => m.skins.some((s) => s.code.toLowerCase() === code.toLowerCase()));
          if (found) setSelectedMesh(found);
        }
      })
      .catch(() => setLoading(false));
  }, [cat, dataPrefix]);

  const availableMods = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => m.skins.forEach((sk) => s.add(sk.mod)));
    return Array.from(s).sort();
  }, [meshes]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return meshes.filter((m) => {
      if (modFilter && !m.skins.some((s) => s.mod === modFilter)) return false;
      if (!q) return true;
      if (m.key.toLowerCase().includes(q) || m.msha.toLowerCase().includes(q)) return true;
      if (m.edu.toLowerCase().includes(q)) return true;
      if (m.skels.some((sk) => sk.toLowerCase().includes(q))) return true;
      return m.skins.some(
        (s) =>
          s.code.toLowerCase().includes(q) ||
          s.csha.toLowerCase().includes(q) ||
          s.dsha.toLowerCase().includes(q) ||
          s.fac.toLowerCase().includes(q) ||
          s.mod.toLowerCase().includes(q) ||
          s.occ.toLowerCase().includes(q)
      );
    });
  }, [meshes, query, modFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const curPage = Math.min(page, totalPages);
  const pageItems = filtered.slice((curPage - 1) * PAGE_SIZE, curPage * PAGE_SIZE);

  const openMesh = (m) => {
    setSelectedMesh(m);
    const url = new URL(window.location.href);
    url.searchParams.set('cat', cat);
    url.searchParams.set('mesh', m.m8);
    window.history.replaceState({}, '', url.toString());
  };

  const closeMesh = () => {
    setSelectedMesh(null);
    const url = new URL(window.location.href);
    url.searchParams.delete('mesh');
    window.history.replaceState({}, '', url.toString());
  };

  const selectCat = (id) => {
    setCat(id);
    setSelectedMesh(null);
    const url = new URL(window.location.href);
    url.searchParams.set('cat', id);
    url.searchParams.delete('mesh');
    window.history.replaceState({}, '', url.toString());
  };

  return (
    <Layout title="Visual Codex / 圖鑑瀏覽" description="M2TW Unit & Mount Visual Codex">
      <div className="codex-wrap">
        <div className="codex-tabs">
          {manifest.map((c) => (
            <button
              key={c.id}
              type="button"
              className={`codex-tab ${cat === c.id ? 'active' : ''}`}
              onClick={() => selectCat(c.id)}
            >
              <span>{c.label}</span>
              <span className="codex-badge">{c.meshes}</span>
            </button>
          ))}
        </div>

        <div className="codex-toolbar">
          <input
            type="text"
            className="codex-search"
            placeholder="Search Short Code (M2-00001), SHA256, Mesh, Faction, Skeleton, Unit..."
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
          />
          <select
            className="codex-select"
            value={modFilter}
            onChange={(e) => {
              setModFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Mods ({availableMods.length})</option>
            {availableMods.map((mod) => (
              <option key={mod} value={mod}>
                {mod}
              </option>
            ))}
          </select>
          <div className="codex-count">
            {loading ? 'Loading...' : `${filtered.length.toLocaleString()} meshes`}
          </div>
        </div>

        {loading ? (
          <div className="codex-loading">Loading category data...</div>
        ) : (
          <>
            <div className="codex-grid">
              {pageItems.map((m) => {
                const rep = m.skins[0];
                const codeRange =
                  m.skins.length === 1
                    ? rep.code
                    : `${rep.code} ~ ${m.skins[m.skins.length - 1].code}`;
                return (
                  <div key={m.msha} className="codex-card" onClick={() => openMesh(m)}>
                    <div className="codex-card-img">
                      <img src={`${imgPrefix}${rep.cid}__front.webp`} alt={m.key} loading="lazy" />
                      <span className="codex-skin-pill">{m.skins.length} skins</span>
                    </div>
                    <div className="codex-card-body">
                      <div className="codex-card-title" title={m.key}>
                        {m.key}
                      </div>
                      <div className="codex-card-code">{codeRange}</div>
                      <div className="codex-card-skel" title={m.skels.join(', ')}>
                        {m.skels.length ? m.skels.join(', ') : 'No skeleton'}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="codex-pager">
              <button
                type="button"
                disabled={curPage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Prev
              </button>
              <span>
                Page {curPage} / {totalPages}
              </span>
              <button
                type="button"
                disabled={curPage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </button>
            </div>
          </>
        )}

        {selectedMesh && (
          <div className="codex-modal-backdrop" onClick={closeMesh}>
            <div className="codex-modal" onClick={(e) => e.stopPropagation()}>
              <div className="codex-modal-header">
                <div>
                  <h2 style={{ margin: 0 }}>{selectedMesh.key}</h2>
                  <div className="codex-modal-sub">
                    Mesh SHA256: <code>{selectedMesh.msha}</code> · Path: <code>{selectedMesh.mp}</code>
                  </div>
                  <div className="codex-modal-sub">
                    Skeletons:{' '}
                    {selectedMesh.skels.map((s) => (
                      <button
                        key={s}
                        type="button"
                        className="codex-copy-btn"
                        style={{ marginRight: 6 }}
                        onClick={() => {
                          setQuery(s);
                          setPage(1);
                          closeMesh();
                        }}
                        title={`Filter Codex by skeleton: ${s}`}
                      >
                        {s}
                      </button>
                    ))}
                    {' · '}
                    <a href="/guide/skeletons" target="_blank" rel="noreferrer">
                      Skeleton & Animation Guide
                    </a>
                    {' · '}
                    <a
                      href={`https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_md/${cat}/${selectedMesh.md}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Raw Markdown on GitHub
                    </a>
                  </div>
                  {selectedMesh.edu && (
                    <div className="codex-modal-sub">Units: {selectedMesh.edu}</div>
                  )}
                </div>
                <button type="button" className="codex-close-btn" onClick={closeMesh}>
                  ✕
                </button>
              </div>

              <div className="codex-modal-body">
                {selectedMesh.skins.map((s) => (
                  <div key={s.csha} className="codex-skin-block">
                    <div className="codex-skin-head">
                      <strong>
                        {s.code} · {s.fac} ({s.mod})
                      </strong>
                      <div className="codex-copy-row">
                        <CopyBtn label="Code" value={s.code} />
                        <CopyBtn label="Combo" value={s.csha} />
                        <CopyBtn label="Mesh" value={selectedMesh.msha} />
                        <CopyBtn label="Diffuse" value={s.dsha} />
                        <CopyBtn label="Att" value={s.asha} />
                      </div>
                    </div>

                    <div className="codex-views">
                      <figure>
                        <img src={`${imgPrefix}${s.cid}__front.webp`} alt={`${s.code} front`} loading="lazy" />
                        <figcaption>{cat === '13_weapons_shields' ? '3/4 View' : 'Front T-pose (Unarmed)'}</figcaption>
                      </figure>
                      {cat !== '13_weapons_shields' && (
                        <figure>
                          <img src={`${imgPrefix}${s.cid}__back.webp`} alt={`${s.code} back`} loading="lazy" />
                          <figcaption>Back T-pose (Unarmed)</figcaption>
                        </figure>
                      )}
                    </div>

                    {s.heads && (
                      <div className="codex-heads">
                        <div className="codex-heads-label">Head / Helmet Variants:</div>
                        <img src={`${imgPrefix}${s.cid}__heads.webp`} alt={`${s.code} heads`} loading="lazy" />
                      </div>
                    )}

                    <div className="codex-meta-grid">
                      <div><b>Occurrences:</b> {s.occ}</div>
                      <div><b>Diffuse Path:</b> <code>{s.dp}</code></div>
                      <div><b>Body Submeshes:</b> {s.sub}</div>
                      <div><b>Animations:</b> {s.act}</div>
                      <div><b>Stripped Weapons:</b> {s.wep}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}
