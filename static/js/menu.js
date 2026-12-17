// The phone menu.
const menu = document.getElementById('menu');

document.getElementById('menuOpen').addEventListener('click', () => menu.showModal());
document.getElementById('menuClose').addEventListener('click', () => menu.close());

// Going from a phone to a wide screen (or turning a tablet) hides the menu button, so close the menu too.
matchMedia('(min-width: 900px)').addEventListener('change', (wide) => {
  if (wide.matches && menu.open) menu.close();
});
