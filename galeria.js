(() => {
  const gallery = document.querySelector('.gallery');
  const dialog = document.getElementById('scene-viewer');
  if (!gallery || !dialog) return;

  const viewerImage = document.getElementById('viewer-image');
  const viewerTitle = document.getElementById('viewer-title');
  const viewerStatus = document.getElementById('viewer-status');
  const closeButton = dialog.querySelector('.viewer-close');
  const previousButton = document.getElementById('viewer-previous');
  const nextButton = document.getElementById('viewer-next');
  const imageWrap = dialog.querySelector('.viewer-image-wrap');
  const entries = Array.from(gallery.querySelectorAll('.card figure')).map((figure, index) => {
    const image = figure.querySelector('img');
    const title = figure.querySelector('h2');
    if (!image) return null;

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'viewer-trigger';
    trigger.setAttribute('aria-label', `Ampliar cena ${index + 1}: ${title ? title.textContent.trim() : image.alt}`);
    trigger.setAttribute('aria-haspopup', 'dialog');
    trigger.setAttribute('aria-controls', 'scene-viewer');
    image.parentNode.insertBefore(trigger, image);
    trigger.appendChild(image);

    return { image, title: title ? title.textContent.trim() : `Cena ${index + 1}`, trigger };
  }).filter(Boolean);

  if (!entries.length || !viewerImage || !viewerTitle || !viewerStatus || !closeButton || !previousButton || !nextButton) return;

  let activeIndex = 0;
  let returnFocusTo = null;
  let swipeStart = null;

  const isOpen = () => dialog.open || dialog.hasAttribute('open');

  function showEntry(index) {
    activeIndex = (index + entries.length) % entries.length;
    const entry = entries[activeIndex];
    viewerImage.src = entry.image.currentSrc || entry.image.src;
    viewerImage.alt = entry.image.alt;
    viewerImage.width = entry.image.naturalWidth || Number(entry.image.getAttribute('width')) || 1;
    viewerImage.height = entry.image.naturalHeight || Number(entry.image.getAttribute('height')) || 1;
    viewerTitle.textContent = entry.title;
    viewerStatus.textContent = `Cena ${activeIndex + 1} de ${entries.length}: ${entry.title}`;
  }

  function restoreFocus() {
    document.documentElement.classList.remove('viewer-open');
    dialog.removeAttribute('data-fallback');
    if (returnFocusTo && returnFocusTo.isConnected) {
      try { returnFocusTo.focus({ preventScroll: true }); }
      catch (_) { returnFocusTo.focus(); }
    }
    returnFocusTo = null;
  }

  function closeViewer() {
    if (typeof dialog.close === 'function' && dialog.open && !dialog.hasAttribute('data-fallback')) {
      dialog.close();
      return;
    }
    dialog.removeAttribute('open');
    restoreFocus();
  }

  function openViewer(index, trigger) {
    if (isOpen()) return;
    returnFocusTo = trigger || document.activeElement;
    showEntry(index);
    document.documentElement.classList.add('viewer-open');
    if (typeof dialog.showModal === 'function') {
      try {
        dialog.showModal();
      } catch (_) {
        dialog.setAttribute('data-fallback', '');
        dialog.setAttribute('open', '');
      }
    } else {
      dialog.setAttribute('data-fallback', '');
      dialog.setAttribute('open', '');
    }
    closeButton.focus();
  }

  entries.forEach((entry, index) => {
    entry.trigger.addEventListener('click', () => openViewer(index, entry.trigger));
  });
  closeButton.addEventListener('click', closeViewer);
  previousButton.addEventListener('click', () => showEntry(activeIndex - 1));
  nextButton.addEventListener('click', () => showEntry(activeIndex + 1));

  dialog.addEventListener('cancel', event => {
    event.preventDefault();
    closeViewer();
  });
  dialog.addEventListener('close', restoreFocus);
  dialog.addEventListener('click', event => {
    if (event.target === dialog) closeViewer();
  });
  dialog.addEventListener('keydown', event => {
    if (!isOpen()) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      closeViewer();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      showEntry(activeIndex - 1);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      showEntry(activeIndex + 1);
    } else if (event.key === 'Tab') {
      const controls = Array.from(dialog.querySelectorAll('button:not([disabled])'));
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });

  imageWrap.addEventListener('touchstart', event => {
    const touch = event.changedTouches[0];
    swipeStart = { x: touch.clientX, y: touch.clientY };
  }, { passive: true });
  imageWrap.addEventListener('touchend', event => {
    if (!swipeStart) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - swipeStart.x;
    const dy = touch.clientY - swipeStart.y;
    if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 1.25) {
      showEntry(activeIndex + (dx < 0 ? 1 : -1));
    }
    swipeStart = null;
  }, { passive: true });
  imageWrap.addEventListener('touchcancel', () => { swipeStart = null; }, { passive: true });
})();
