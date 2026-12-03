import type { JSX } from 'react';

export function KararOdasi({ slug }: { slug: string | null }): JSX.Element {
  if (!slug) {
    return (
      <>
        <header>
          <div className="wrap">
            <div className="top">
              <div className="l">
                <strong>Karar Odası</strong>
              </div>
            </div>
          </div>
        </header>
        <main>
          <div className="wrap">
            <div id="stage" aria-live="polite">
              <h2>Proje seçilmedi</h2>
              <p className="sub">
                Karar odasını açmak için adres çubuğunda bir film belirtin veya proje listesinden bir film seçin.
              </p>
              <div className="row">
                <a className="btn main" href="/">
                  Proje listesine dön
                </a>
              </div>
            </div>
          </div>
        </main>
        <footer>
          <div className="wrap">
            <span>AffeXFILM Karar Odası</span>
          </div>
        </footer>
      </>
    );
  }

  return (
    <>
      <header>
        <div className="wrap">
          <div className="top">
            <div className="l">
              <strong>{slug}</strong>
            </div>
          </div>
          <nav className="bar" aria-label="Ekranlar" />
          <div className="bar-note" />
        </div>
      </header>
      <main>
        <div className="wrap">
          <div id="stage" aria-live="polite">
            <p className="muted">Pilot durumu bekleniyor...</p>
          </div>
        </div>
      </main>
      <footer>
        <div className="wrap">
          <span>AffeXFILM Karar Odası</span>
        </div>
      </footer>
    </>
  );
}
