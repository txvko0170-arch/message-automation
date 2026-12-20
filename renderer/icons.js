// Inline SVG icons for the sidebar and pages.
window.OMNI_ICONS = {
  rubika: `
    <svg viewBox="0 0 48 48" aria-hidden="true">
      <defs>
        <linearGradient id="rb-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#8b5cff"/>
          <stop offset="1" stop-color="#4a2bd6"/>
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="44" height="44" rx="13" fill="url(#rb-g)"/>
      <path d="M24 12c-7 0-12.5 4.7-12.5 10.5 0 3.2 1.6 6 4.2 7.9-.3 1.9-1.2 3.5-2.7 4.7 2.9-.1 5.5-1 7.5-2.5 1.1.3 2.3.4 3.5.4 7 0 12.5-4.7 12.5-10.5S31 12 24 12z" fill="#fff"/>
      <path d="M18.2 23.4l4.1-4.2 3 3.3c.5.5 1.2.5 1.7 0l3.2-3.3 3.4 3.4" fill="none" stroke="#5a36e8" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`,
  telegram: `
    <svg viewBox="0 0 48 48" aria-hidden="true">
      <circle cx="24" cy="24" r="22" fill="#229ED9"/>
      <path d="M35.4 14.6 11.9 23.7c-.9.4-.9 1.6 0 2l5.4 1.9 2 6.3c.3.8 1.2 1 1.8.5l3.1-2.8 5.7 4.2c.7.5 1.7.1 1.9-.7l4.5-19c.2-.9-.6-1.7-1.5-1.4z" fill="#fff"/>
      <path d="M19.5 27.4 31 18" fill="none" stroke="#c9e8f7" stroke-width="1.6" stroke-linecap="round"/>
    </svg>`,
  whatsapp: `
    <svg viewBox="0 0 48 48" aria-hidden="true">
      <circle cx="24" cy="24" r="22" fill="#25D366"/>
      <path d="M24 11.5c-6.9 0-12.5 5.5-12.5 12.3 0 2.3.6 4.4 1.8 6.3l-1.9 6.2 6.5-1.8c1.8 1 3.9 1.6 6.1 1.6 6.9 0 12.5-5.5 12.5-12.3S30.9 11.5 24 11.5z" fill="#fff"/>
      <path d="M19.6 16.9c.4-.1.8 0 1 .4l1.4 2.9c.2.4.1.8-.2 1.1l-1 1c.7 1.9 2.2 3.4 4.1 4.2l1-1.1c.3-.3.7-.4 1.1-.2l3 1.4c.4.2.6.6.5 1-.3 1.5-1.6 2.5-3.1 2.5-5.6 0-10.2-4.6-10.2-10.1 0-1.5 1-2.8 2.4-3.1z" fill="#1f9d55"/>
    </svg>`,
  dev: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M8 8l-4 4 4 4"/>
      <path d="M16 8l4 4-4 4"/>
      <path d="M13.5 6l-3 12"/>
    </svg>`,
  pick: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="7"/>
      <circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/>
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>
    </svg>`,
  play: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d="M8 5.3v13.4a1 1 0 0 0 1.53.85l10.6-6.7a1 1 0 0 0 0-1.7L9.53 4.45A1 1 0 0 0 8 5.3z"/>
    </svg>`,
  contacts: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="9" cy="8" r="3.2"/>
      <path d="M3.5 19c.6-3.1 2.8-5 5.5-5s4.9 1.9 5.5 5"/>
      <path d="M16 5.3a3 3 0 0 1 0 5.4"/>
      <path d="M17.5 14.3c1.6.6 2.7 2.1 3 4.2"/>
    </svg>`,
  folder: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2.2h7a2 2 0 0 1 2 2v7.8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>
    </svg>`,
  gear: `
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="3.2"/>
      <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.2a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.2a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3h.1a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.2a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9v.1a1.7 1.7 0 0 0 1.5 1h.2a2 2 0 1 1 0 4h-.2a1.7 1.7 0 0 0-1.5 1z"/>
    </svg>`
};
