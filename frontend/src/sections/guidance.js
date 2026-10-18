/** Guidance topic cards (docs/09 §F): every card names its source, link and check date. */
import { el, clear } from '../lib/dom.js';

export function formatDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return `${d} ${months[m - 1]} ${y}`;
}

export function renderTopics(container, guidance) {
  clear(container);
  container.id = 'guidance-topics';
  for (const topic of guidance.topics) {
    container.append(
      el('article', { class: 'card topic' }, [
        el('h3', { class: 'topic-title', text: topic.title }),
        el('p', { text: topic.summary }),
        el(
          'ul',
          { class: 'sources' },
          topic.sources.map((src) =>
            el('li', {}, [
              'Source: ',
              el('a', { href: src.url, rel: 'noopener noreferrer', target: '_blank', text: src.organisation }),
              ` — ${src.title} (checked ${formatDate(src.last_checked)})`,
            ]),
          ),
        ),
      ]),
    );
  }
}
