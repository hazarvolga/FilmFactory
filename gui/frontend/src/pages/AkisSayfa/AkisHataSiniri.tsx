import { Component, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
  /** Uyarıdaki özne; yoksa "Bu adımın ekranı". */
  baslik?: string;
  /** Verilirse aynı aracın eski sekmeli çalışma alanındaki adresi bağlantı olarak çıkar. */
  eskiEkranHref?: string;
  /** Değişince hata durumu temizlenir (çocuklar hata yokken yeniden bağlanmaz). */
  sifirla?: unknown;
}

interface Durum { hata: Error | null }

/** Gömülü bir ekran çökerse yalnız o bölüm uyarıya döner; menü ve sayfanın kalanı çalışmaya devam eder. */
export class AkisHataSiniri extends Component<Props, Durum> {
  state: Durum = { hata: null };

  static getDerivedStateFromError(hata: unknown): Durum {
    return { hata: hata instanceof Error ? hata : new Error(String(hata)) };
  }

  componentDidUpdate(onceki: Props): void {
    if (this.state.hata && onceki.sifirla !== this.props.sifirla) this.setState({ hata: null });
  }

  private yenidenDene = () => { this.setState({ hata: null }); };

  render() {
    const { hata } = this.state;
    if (!hata) return this.props.children;
    const { baslik = 'Bu adımın ekranı', eskiEkranHref } = this.props;
    return (
      <div className="akis-serit s-eskimis" role="alert">
        <p>{baslik} açılamadı: {hata.message}</p>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={this.yenidenDene}>Yeniden dene</button>
        {eskiEkranHref && <a className="akis-dugme akis-dugme-kucuk" href={eskiEkranHref}>Eski ekranda aç</a>}
      </div>
    );
  }
}
