import React, { useEffect } from 'react';

const BASE_URL = 'http://localhost:3000';
const DEFAULT_IMAGE = `${BASE_URL}/og-image.png`;

export default function SEO({
  title = 'FinTrack — Личный финансовый учёт',
  description = 'Управляйте доходами, расходами и накоплениями. Отслеживайте баланс, категории трат и курсы валют.',
  canonical,
  noindex = false,
  jsonLd = null,
  type = 'website'
}) {
  const fullTitle = title.includes('FinTrack') ? title : `${title} | FinTrack`;
  const canonicalUrl = canonical ? `${BASE_URL}${canonical}` : `${BASE_URL}${window.location.pathname}`;

  useEffect(() => {
    document.title = fullTitle;

    const setMeta = (selector, content) => {
      let el = document.querySelector(selector);
      if (!el) {
        el = document.createElement('meta');
        const match = selector.match(/\[(\w+)="([^"]+)"\]/);
        if (match) el.setAttribute(match[1], match[2]);
        document.head.appendChild(el);
      }
      el.setAttribute('content', content);
    };

    const setLink = (rel, href) => {
      let el = document.querySelector(`link[rel="${rel}"]`);
      if (!el) {
        el = document.createElement('link');
        el.setAttribute('rel', rel);
        document.head.appendChild(el);
      }
      el.setAttribute('href', href);
    };

    setMeta('[name="description"]', description);
    setMeta('[name="robots"]', noindex ? 'noindex, nofollow' : 'index, follow');
    setLink('canonical', canonicalUrl);
    setMeta('[property="og:title"]', fullTitle);
    setMeta('[property="og:description"]', description);
    setMeta('[property="og:url"]', canonicalUrl);
    setMeta('[property="og:type"]', type);
    setMeta('[property="og:image"]', DEFAULT_IMAGE);
    setMeta('[property="og:site_name"]', 'FinTrack');
    setMeta('[property="og:locale"]', 'ru_RU');
    setMeta('[name="twitter:card"]', 'summary_large_image');
    setMeta('[name="twitter:title"]', fullTitle);
    setMeta('[name="twitter:description"]', description);
    setMeta('[name="twitter:image"]', DEFAULT_IMAGE);

    const existingScript = document.querySelector('script[data-seo="jsonld"]');
    if (jsonLd) {
      const script = existingScript || document.createElement('script');
      script.type = 'application/ld+json';
      script.setAttribute('data-seo', 'jsonld');
      script.textContent = JSON.stringify(jsonLd);
      if (!existingScript) document.head.appendChild(script);
    } else if (existingScript) {
      existingScript.remove();
    }
  }, [fullTitle, description, canonicalUrl, noindex, jsonLd, type]);

  return null;
}