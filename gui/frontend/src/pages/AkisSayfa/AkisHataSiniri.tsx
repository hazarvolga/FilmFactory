import { Component, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
  /** Uyarıdaki özne; yoksa "Bu adımın ekranı". */
  baslik?: string;
  /** Değişince hata durumu temizlenir (çocuklar hata yokken yeniden bağlanmaz). */
  sifirla?: unknown;
  /** Uyarıda "Yeniden dene"nin yanında ikinci eylem (ör. çekmeceyi kapat). */
  eylem?: { metin: string; onClick: () => void };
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
    const { baslik = 'Bu adımın ekranı' } = this.props;
    return (
      <div className="akis-serit s-eskimis" role="alert">
        <p>{baslik} açılamadı: {hata.message}</p>
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={this.yenidenDene}>Yeniden dene</button>
        {this.props.eylem && (
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={this.props.eylem.onClick}>{this.props.eylem.metin}</button>
        )}
      </div>
    );
  }
}
