if (location.pathname === '/settings') {
    let checking = false;
    const refreshAccounts = async () => {
        if (checking || document.hidden || document.querySelector('form[action*="/install/"] button:disabled')) return;
        checking = true;
        try {
            const response = await fetch('/settings', {cache:'no-store'});
            if (!response.ok) return;
            const fresh = new DOMParser().parseFromString(await response.text(),'text/html');
            const current = document.querySelectorAll('.account-row');
            fresh.querySelectorAll('.account-row').forEach((row,i) => {
                if (current[i] && current[i].innerHTML !== row.innerHTML) current[i].replaceWith(row);
            });
        } catch {} finally {checking=false;}
    };
    window.addEventListener('focus',refreshAccounts);
    setInterval(() => {
        if ([...document.querySelectorAll('.account-row [role=status]')].some(s=>s.textContent.includes('진행 중'))) refreshAccounts();
    },2500);
}
