import { passcodeForm } from './api.js';

passcodeForm(document.querySelector('[data-passcode]'), () => location.reload());
document.getElementById('passcode').focus();
