(() => {
  const gallery = document.querySelector('.gallery');
  const dialog = document.getElementById('scene-viewer');

  // Só aprimora a galeria quando a API modal nativa e toda a estrutura existem.
  // Sem suporte, as imagens permanecem como conteúdo comum, sem botões sem ação.
  if (!gallery || !dialog || typeof dialog.showModal !== 'function') return;

  const viewerImage = document.getElementById('viewer-image');
  const viewerTitle = document.getElementById('viewer-title');
  const viewerStatus = document.getElementById('viewer-status');
  const closeButton = dialog.querySelector('.viewer-close');
  const previousButton = document.getElementById('viewer-previous');
  const nextButton = document.getElementById('viewer-next');
  const imageWrap = dialog.querySelector('.viewer-image-wrap');
  if (!viewerImage || !viewerTitle || !viewerStatus || !closeButton || !previousButton || !nextButton || !imageWrap) return;

  const entries = Array.from(gallery.querySelectorAll('.card figure')).map((figure, index) => {
    const image = figure.querySelector('img');
    if (!image) return null;
    const title = figure.querySelector('h2');
    return {
      image,
      title: title ? title.textContent.trim() : `Cena ${index + 1}`,
      number: index + 1,
      trigger: null,
    };
  }).filter(Boolean);
  if (!entries.length) return;

  // Os botões são criados apenas após a verificação integral da funcionalidade.
  entries.forEach(entry => {
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'viewer-trigger';
    trigger.setAttribute('aria-label', `Ampliar cena ${entry.number}: ${entry.title}. ${entry.image.alt}`);
    trigger.setAttribute('aria-haspopup', 'dialog');
    trigger.setAttribute('aria-controls', 'scene-viewer');
    entry.image.parentNode.insertBefore(trigger, entry.image);
    trigger.appendChild(entry.image);
    entry.trigger = trigger;
  });

  let activeIndex = 0;
  let returnFocusTo = null;
  let swipeStart = null;
  let enhancementDisabled = false;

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
    const target = returnFocusTo;
    returnFocusTo = null;
    if (target && target.isConnected) {
      try { target.focus({ preventScroll: true }); }
      catch (_) { try { target.focus(); } catch (_) { /* Falha de foco não pode prender a navegação. */ } }
    }
  }

  function closeViewer() {
    if (typeof dialog.close === 'function' && dialog.open) {
      try {
        dialog.close();
        restoreFocus();
        return;
      } catch (_) {
        // Prossegue com a limpeza local se a API de fechamento também falhar.
      }
    }
    dialog.removeAttribute('open');
    restoreFocus();
  }

  function disableEnhancement() {
    if (enhancementDisabled) return;
    enhancementDisabled = true;
    entries.forEach(entry => {
      if (!entry.trigger || !entry.trigger.parentNode) return;
      if (returnFocusTo === entry.trigger) {
        entry.image.setAttribute('tabindex', '-1');
        returnFocusTo = entry.image;
      }
      entry.trigger.parentNode.insertBefore(entry.image, entry.trigger);
      entry.trigger.remove();
      entry.trigger = null;
    });
  }

  function openViewer(index, trigger) {
    if (isOpen() || enhancementDisabled) return;
    returnFocusTo = trigger || document.activeElement;
    showEntry(index);
    document.documentElement.classList.add('viewer-open');
    try {
      dialog.showModal();
    } catch (_) {
      // Não simula modal não suportado: desfaz o bloqueio e a própria melhoria.
      if (dialog.open && typeof dialog.close === 'function') {
        try { dialog.close(); } catch (_) { dialog.removeAttribute('open'); }
      } else {
        dialog.removeAttribute('open');
      }
      disableEnhancement();
      restoreFocus();
      return;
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
    }
    // O diálogo modal nativo já contém o foco; não duplicar a lógica de Tab.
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
