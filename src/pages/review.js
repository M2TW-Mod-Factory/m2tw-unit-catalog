import React, { useEffect, useMemo, useState } from 'react';
import Layout from '@theme/Layout';
import useBaseUrl from '@docusaurus/useBaseUrl';

const STORAGE_KEY = 'm2tw_similar_body_decisions_v1';

export default function ReviewCandidates() {
  const dataUrl = useBaseUrl('/data/similar_candidates_review.json?v=20261229l');
  const imgPrefix = useBaseUrl('/images/');
  const [payload, setPayload] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [filter, setFilter] = useState('pending');
  const [page, setPage] = useState(1);
  const [copied, setCopied] = useState(false);
  const PAGE_SIZE = 50;

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) setDecisions(JSON.parse(raw));
    } catch {
      // ignore invalid storage payload
    }
    fetch(dataUrl)
      .then((r) => r.json())
      .then(setPayload)
      .catch(() => {});
  }, [dataUrl]);

  const setPairDecision = (pairKey, val) => {
    setDecisions((prev) => {
      const next = { ...prev };
      if (prev[pairKey] === val) delete next[pairKey];
      else next[pairKey] = val;
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore quota errors
      }
      return next;
    });
  };

  const candidates = payload?.top_candidates || [];
  const counts = useMemo(() => {
    let approved = 0;
    let rejected = 0;
    for (const c of candidates) {
      const k = `${c.a.sha}:${c.b.sha}`;
      if (decisions[k] === 'approve') approved += 1;
      else if (decisions[k] === 'reject') rejected += 1;
    }
    return { approved, rejected, pending: candidates.length - approved - rejected };
  }, [candidates, decisions]);

  const visibleAll = useMemo(() => {
    return candidates.filter((c) => {
      const k = `${c.a.sha}:${c.b.sha}`;
      const d = decisions[k] || 'pending';
      return filter === 'all' || filter === d;
    });
  }, [candidates, decisions, filter]);

  const totalPages = Math.max(1, Math.ceil(visibleAll.length / PAGE_SIZE));
  const curPage = Math.min(page, totalPages);
  const visible = useMemo(
    () => visibleAll.slice((curPage - 1) * PAGE_SIZE, curPage * PAGE_SIZE),
    [visibleAll, curPage]
  );

  const copyApproved = () => {
    const approved = candidates
      .filter((c) => decisions[`${c.a.sha}:${c.b.sha}`] === 'approve')
      .map((c) => ({
        a_sha: c.a.sha,
        a_key: c.a.key,
        b_sha: c.b.sha,
        b_key: c.b.key,
      }));
    navigator.clipboard?.writeText(JSON.stringify(approved, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <Layout title="Review Similar Bodies" description="Side-by-side manual review for unmerged similar-body candidates">
      <main style={{ maxWidth: 1280, margin: '0 auto', padding: '20px 16px 64px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginBottom: 16 }}>
          <div>
            <h1 style={{ margin: 0, fontSize: '1.5rem' }}>
              Similar Body Review / 相似素體人工並排審核
            </h1>
            <div style={{ fontSize: '0.85rem', opacity: 0.78, marginTop: 4 }}>
              {payload
                ? `All ${candidates.length.toLocaleString()} unmerged candidates · Approved: ${counts.approved} · Rejected: ${counts.rejected} · Pending: ${counts.pending}`
                : 'Loading candidates...'}
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <a className="button button--secondary button--sm" href={useBaseUrl('/')}>
              ← Back to Codex
            </a>
            <button
              type="button"
              className="button button--primary button--sm"
              disabled={counts.approved === 0}
              onClick={copyApproved}
            >
              {copied ? '✓ Copied Approved JSON!' : `📋 Copy Approved (${counts.approved})`}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
          {[
            ['all', `All (${candidates.length})`],
            ['pending', `Pending (${counts.pending})`],
            ['approve', `Approved (${counts.approved})`],
            ['reject', `Rejected (${counts.rejected})`],
          ].map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={`button button--sm ${filter === id ? 'button--primary' : 'button--outline button--secondary'}`}
              onClick={() => { setFilter(id); setPage(1); }}
            >
              {label}
            </button>
          ))}
        </div>

        <div style={{ display: 'grid', gap: 14 }}>
          {visible.map((c, idx) => {
            const pairKey = `${c.a.sha}:${c.b.sha}`;
            const status = decisions[pairKey];
            const borderColor =
              status === 'approve'
                ? 'var(--ifm-color-success)'
                : status === 'reject'
                ? 'var(--ifm-color-danger)'
                : 'var(--ifm-color-emphasis-300)';
            return (
              <div
                key={pairKey}
                style={{
                  border: `2px solid ${borderColor}`,
                  borderRadius: 10,
                  padding: 12,
                  background: 'var(--ifm-card-background-color)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
                  <div style={{ fontSize: '0.84rem' }}>
                    <b>#{(curPage - 1) * PAGE_SIZE + idx + 1}</b> · Score <code>{c.score.toFixed(2)}</code> · Jaccard <code>{c.jaccard.toFixed(2)}</code>
                    {c.body_diff_pct !== null && (
                      <>
                        {' '}
                        · Body Δ <code>{c.body_diff_pct}%</code>
                      </>
                    )}{' '}
                    · <code>{c.dir}</code>
                  </div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      type="button"
                      className={`button button--sm ${status === 'approve' ? 'button--success' : 'button--outline button--success'}`}
                      onClick={() => setPairDecision(pairKey, 'approve')}
                    >
                      ✅ 同素體 / Merge
                    </button>
                    <button
                      type="button"
                      className={`button button--sm ${status === 'reject' ? 'button--danger' : 'button--outline button--danger'}`}
                      onClick={() => setPairDecision(pairKey, 'reject')}
                    >
                      ❌ 不同 / Skip
                    </button>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 12 }}>
                  {[c.a, c.b].map((side) => (
                    <div
                      key={side.sha}
                      style={{
                        display: 'flex',
                        gap: 12,
                        alignItems: 'center',
                        padding: 8,
                        borderRadius: 8,
                        background: 'var(--ifm-background-surface-color)',
                        border: '1px solid var(--ifm-color-emphasis-200)',
                      }}
                    >
                      {side.img ? (
                        <img
                          src={`${imgPrefix}${side.img}`}
                          alt={side.key}
                          loading="lazy"
                          style={{ width: 120, height: 120, objectFit: 'contain', borderRadius: 6, background: '#1b1d21', flexShrink: 0 }}
                        />
                      ) : (
                        <div style={{ width: 120, height: 120, display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#1b1d21', borderRadius: 6, fontSize: '0.75rem', opacity: 0.6, flexShrink: 0 }}>
                          No preview
                        </div>
                      )}
                      <div style={{ minWidth: 0, fontSize: '0.8rem', lineHeight: 1.45 }}>
                        <div style={{ fontWeight: 700, wordBreak: 'break-all' }}>{side.key}</div>
                        <div>ID: <code>{side.id}</code></div>
                        <div>Mod: <code>{side.mod || 'unknown'}</code></div>
                        <div>Body tris: <code>{side.body_max_tris}</code></div>
                        <div>SHA: <code>{side.sha.slice(0, 12)}</code></div>
                      </div>
                    </div>
                  ))}
                </div>

                <div style={{ marginTop: 8, fontSize: '0.75rem', opacity: 0.85 }}>
                  <b>Shared ({c.shared_groups.length}):</b>{' '}
                  {c.shared_groups.map((g) => (
                    <code key={g} style={{ marginRight: 6 }}>{g}</code>
                  ))}
                </div>
              </div>
            );
          })}
        </div>

        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 12, marginTop: 24 }}>
          <button
            type="button"
            className="button button--secondary button--sm"
            disabled={curPage <= 1}
            onClick={() => { setPage((p) => Math.max(1, p - 1)); window.scrollTo(0, 0); }}
          >
            ← Prev
          </button>
          <span style={{ fontSize: '0.88rem' }}>
            Page {curPage} / {totalPages} ({visibleAll.length.toLocaleString()} pairs)
          </span>
          <button
            type="button"
            className="button button--secondary button--sm"
            disabled={curPage >= totalPages}
            onClick={() => { setPage((p) => Math.min(totalPages, p + 1)); window.scrollTo(0, 0); }}
          >
            Next →
          </button>
        </div>
      </main>
    </Layout>
  );
}
