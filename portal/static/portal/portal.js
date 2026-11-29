(function () {
  // Mobile menu
  var btn = document.getElementById('mm'), side = document.getElementById('side');
  if (btn && side) btn.addEventListener('click', function () {
    var open = side.classList.toggle('open'); btn.setAttribute('aria-expanded', open);
  });
  // Confirm dangerous actions: <form data-confirm="Are you sure?">
  document.addEventListener('submit', function (e) {
    var m = e.target.getAttribute('data-confirm');
    if (m && !window.confirm(m)) e.preventDefault();
  });
  // Print buttons: <button data-print>
  document.querySelectorAll('[data-print]').forEach(function (b) { b.addEventListener('click', function () { window.print(); }); });
})();
