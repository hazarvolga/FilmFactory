/** Vite `?inline`: stil sayfası metin olarak gelir (eski Studio stillerinin kapsamlı kullanımı, eskiUyum.tsx). */
declare module '*.css?inline' {
  const css: string;
  export default css;
}
