const toggle = document.getElementById('toggle-password');
if (toggle) toggle.addEventListener('click', () => {
  const input = document.getElementById('password');
  const hidden = input.type === 'password';
  input.type = hidden ? 'text' : 'password';
  toggle.textContent = hidden ? 'Ẩn' : 'Hiện';
  toggle.setAttribute('aria-label', hidden ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
});
