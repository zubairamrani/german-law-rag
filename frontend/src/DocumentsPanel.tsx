import type { Documents } from './api'

/** Who can see what: the user's own matters in full, other matters only as a locked name.
 *  The server decides this (GET /api/documents); locked content never reaches the browser. */
export function DocumentsPanel({ docs }: { docs: Documents | null }) {
  if (!docs) return null
  return (
    <aside className="docs">
      <h2>Datenbestand</h2>
      <details className="laws">
        <summary>{docs.laws.length} öffentliche Gesetze – für alle sichtbar</summary>
        <p>{docs.laws.join(', ')}</p>
      </details>

      {docs.matters.map((m) => (
        <section key={m.name} className={m.accessible ? 'matter' : 'matter locked'}>
          <div className="matter-head">
            <strong>{m.name}</strong>
            <span className={m.accessible ? 'badge' : 'badge lock'}>{m.accessible ? 'Zugriff' : '🔒 kein Zugriff'}</span>
          </div>
          {m.accessible ? (
            <>
              <p className="muted small">{m.client}</p>
              {m.documents.map((d) => (
                <details key={d.title} className="doc">
                  <summary>{d.title}</summary>
                  {d.chunks.map((c) => (
                    <p key={c.section}>
                      <strong>
                        {c.section} – {c.title}:
                      </strong>{' '}
                      {c.content}
                    </p>
                  ))}
                </details>
              ))}
            </>
          ) : (
            <p className="muted small">Ethical Wall: Inhalte werden nicht durchsucht und nicht ausgeliefert.</p>
          )}
        </section>
      ))}
    </aside>
  )
}
