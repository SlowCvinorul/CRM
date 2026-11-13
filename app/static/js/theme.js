(function () {
  'use strict';

  var darkModeKey = 'darkMode';
  var visuallyImpairedKey = 'visuallyImpaired';

  function isEnabled(key) {
    return localStorage.getItem(key) === 'true';
  }

  function applyPreferences() {
    var body = document.body;
    if (!body) return;

    body.classList.toggle('dark-mode', isEnabled(darkModeKey));
    body.classList.toggle('visually-impaired', isEnabled(visuallyImpairedKey));
  }

  // The script is deferred, so applying preferences here avoids a theme flash.
  applyPreferences();

  document.addEventListener('DOMContentLoaded', function () {
    applyPreferences();

    var darkModeToggle = document.getElementById('darkModeToggle');
    var visuallyImpairedToggle = document.getElementById('visuallyImpairedToggle');

    if (darkModeToggle) {
      darkModeToggle.checked = isEnabled(darkModeKey);
      darkModeToggle.addEventListener('change', function () {
        localStorage.setItem(darkModeKey, String(darkModeToggle.checked));
        applyPreferences();
      });
    }

    if (visuallyImpairedToggle) {
      visuallyImpairedToggle.checked = isEnabled(visuallyImpairedKey);
      visuallyImpairedToggle.addEventListener('change', function () {
        localStorage.setItem(visuallyImpairedKey, String(visuallyImpairedToggle.checked));
        applyPreferences();
      });
    }
  });
}());
