// Progressive enhancements. Club/account operations remain native forms.
document.documentElement.classList.add('js');

const themeSelects = document.querySelectorAll('[data-theme-select]');
if (window.ClubHubTheme) {
  const syncThemeControls = () => {
    themeSelects.forEach((select) => { select.value = window.ClubHubTheme.getPreference(); });
  };
  document.querySelectorAll('[data-theme-control]').forEach((control) => { control.hidden = false; });
  themeSelects.forEach((select) => {
    select.addEventListener('change', () => window.ClubHubTheme.setPreference(select.value));
  });
  window.addEventListener('clubhub:themechange', syncThemeControls);
  syncThemeControls();
}

const menuButton = document.querySelector('[data-nav-toggle]');
const navigation = document.querySelector('#app-navigation');
if (menuButton && navigation) {
  menuButton.hidden = false;
  const closeMenu = () => {
    menuButton.setAttribute('aria-expanded', 'false');
    navigation.classList.remove('is-open');
  };
  menuButton.addEventListener('click', () => {
    const open = menuButton.getAttribute('aria-expanded') !== 'true';
    menuButton.setAttribute('aria-expanded', String(open));
    navigation.classList.toggle('is-open', open);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menuButton.getAttribute('aria-expanded') === 'true') {
      closeMenu();
      menuButton.focus();
    }
  });
  window.matchMedia('(min-width: 54rem)').addEventListener('change', closeMenu);
}

document.querySelectorAll('[data-disclosure]').forEach((details) => {
  details.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && details.open) {
      details.open = false;
      details.querySelector('summary').focus();
      event.stopPropagation();
    }
  });
});

document.querySelectorAll('[data-copy-target]').forEach((button) => {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const input = document.getElementById(button.dataset.copyTarget);
    const feedback = document.getElementById(button.dataset.copyFeedback);
    if (!input || !feedback) return;
    try {
      await navigator.clipboard.writeText(input.value);
      feedback.textContent = button.dataset.copySuccess || 'Copied.';
    } catch {
      input.focus();
      input.select();
      feedback.textContent = 'Copy the selected text using your device’s copy command.';
    }
  });
});

const invalidField = document.querySelector('[aria-invalid="true"]');
const repeatSelect = document.querySelector('#repeat');
const repeatUntil = document.querySelector('[data-repeat-until]');
if (repeatSelect && repeatUntil) {
  const updateRepeat = () => {
    repeatUntil.hidden = repeatSelect.value === 'none';
    repeatUntil.querySelector('input').required = repeatSelect.value !== 'none';
  };
  repeatSelect.addEventListener('change', updateRepeat);
  updateRepeat();
}
if (invalidField) {
  const section = invalidField.closest('details');
  if (section) section.open = true;
  invalidField.focus();
}

document.querySelectorAll('form[method="post"]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (event.submitter) {
      event.submitter.setAttribute('aria-busy', 'true');
      event.submitter.disabled = true;
    }
  });
});

window.addEventListener('pageshow', () => {
  document.querySelectorAll('[aria-busy="true"]').forEach((button) => {
    button.removeAttribute('aria-busy');
    button.disabled = false;
  });
});
