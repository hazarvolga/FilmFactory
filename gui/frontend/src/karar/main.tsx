import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './tema.css';
import './hub/hub.css';
import { KararOdasi } from './KararOdasi';

const rawSlug = new URLSearchParams(location.search).get('film');
const slug = rawSlug && rawSlug.trim() ? rawSlug.trim() : null;

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <KararOdasi slug={slug} />
  </StrictMode>,
);
