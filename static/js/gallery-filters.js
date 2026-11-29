/** Non-destructive filtering shared by both galleries. */
(function () {
  'use strict';
  function matches(filename, favorite, query, favoritesOnly) {
    return (!favoritesOnly || favorite) && String(filename || '').toLocaleLowerCase('ru').includes(String(query || '').trim().toLocaleLowerCase('ru'));
  }
  function filterItems(items, query, favoritesOnly) {
    return (items || []).filter((item) => matches(
      item.filename,
      Boolean(item.is_favorite),
      query,
      favoritesOnly,
    ));
  }
  window.WebChatGalleryFilters = { matches, filterItems };
  document.addEventListener('DOMContentLoaded', () => {
    const grid = document.querySelector('.gallery-grid');
    const search = document.getElementById('gallery-filter-search');
    const favorites = document.getElementById('gallery-filter-favorites');
    const count = document.getElementById('gallery-filter-count');
    const empty = document.getElementById('gallery-filter-empty');
    if (!grid || !search || !favorites || !count || !empty) return;
    function apply() {
      const cards = [...grid.querySelectorAll('.gallery-card')];
      let visible = 0;
      cards.forEach(card => {
        const image = card.querySelector('img');
        const favorite = Boolean(card.querySelector('.gallery-card-favorite.is-favorite'));
        card.hidden = !matches(image?.alt, favorite, search.value, favorites.checked);
        if (!card.hidden) visible++;
        if (image && !image.hasAttribute('tabindex')) {
          image.tabIndex = 0;
          image.setAttribute('role', 'button');
          image.setAttribute('aria-label', `Открыть ${image.alt || 'изображение'}`);
          image.addEventListener('keydown', event => {
            if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); image.click(); }
          });
        }
      });
      const text = cards.length ? `Показано ${visible} из ${cards.length}` : '';
      if (count.textContent !== text) count.textContent = text;
      empty.hidden = !cards.length || visible > 0;
    }
    search.addEventListener('input', apply);
    favorites.addEventListener('change', apply);
    new MutationObserver(apply).observe(grid, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
    apply();
  });
})();
