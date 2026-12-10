(() => {
  function getParts(centiseconds) {
    if (!Number.isSafeInteger(centiseconds) || centiseconds < 0) return null;

    const hours = Math.floor(centiseconds / 360000);
    const minutes = Math.floor((centiseconds % 360000) / 6000);
    const seconds = Math.floor((centiseconds % 6000) / 100);
    const hundredths = centiseconds % 100;
    const pad = value => String(value).padStart(2, '0');

    return {
      prefix: `${pad(hours)}:${pad(minutes)}:${pad(seconds)}:`,
      hundredths: pad(hundredths)
    };
  }

  function render($element, centiseconds) {
    const parts = getParts(centiseconds);
    const prefix = parts ? parts.prefix : '--:--:--:';
    const hundredths = parts ? parts.hundredths : '--';
    const formatted = `${prefix}${hundredths}`;

    $element.empty()
      .append(document.createTextNode(prefix))
      .append($('<span>', {
        class: 'walrdlo-time-centiseconds',
        text: hundredths
      }));

    return formatted;
  }

  window.walrdloTime = { render };
})();
