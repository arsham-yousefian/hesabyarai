document.addEventListener('click', event => {
  const password=event.target.closest('[data-password]');
  if(password){const input=document.getElementById(password.dataset.password);input.type=input.type==='password'?'text':'password';password.textContent=input.type==='password'?'نمایش':'پنهان';password.setAttribute('aria-pressed',String(input.type==='text'));}
  const confirm=event.target.closest('[data-confirm]');
  if(confirm&&!window.confirm(confirm.dataset.confirm)){event.preventDefault();return;}
});
document.querySelectorAll('form[method="post"]').forEach(form=>{
  form.addEventListener('submit',event=>{
    if(form.dataset.sending==='yes'){event.preventDefault();return;}
    form.dataset.sending='yes';form.setAttribute('aria-busy','true');
    // Keep the clicked button successful: its action value is needed by the server.
    form.querySelectorAll('button[type="submit"],button:not([type])').forEach(button=>button.classList.add('sending'));
  });
});
window.addEventListener('pageshow',()=>document.querySelectorAll('form').forEach(form=>{delete form.dataset.sending;form.removeAttribute('aria-busy');form.querySelectorAll('.sending').forEach(el=>el.classList.remove('sending'));}));

const proposalAdd = document.querySelector("[data-proposal-add]");
if (proposalAdd) {
  const proposalBody = document.querySelector("[data-proposal-table] tbody");
  proposalAdd.hidden = false;
  proposalAdd.addEventListener("click", () => {
    if (proposalBody.rows.length >= 200) return;
    const row = proposalBody.rows[0].cloneNode(true);
    row.querySelectorAll("input,select").forEach(control => { control.value = ""; });
    proposalBody.append(row);
    row.querySelector("select").focus();
    proposalAdd.disabled = proposalBody.rows.length >= 200;
  });
}
