function showPage(name, param) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));

    const targetPage = document.getElementById('page-' + name);
    if (targetPage) {
        targetPage.classList.add('active');
    }

    var navKey = (name === 'job-detail') ? 'jobs' : name;
    document.querySelectorAll('.nav-link').forEach(function(b) {
        b.classList.toggle('active', b.dataset.goto === navKey && name !== 'auth');
    });

    window.scrollTo({ top: 0, behavior: 'smooth' });
    document.getElementById('navLinks').classList.remove('is-open');

    if (name === 'job-detail' && param) {
        if (typeof window.fetchJobDetail === 'function') {
            window.fetchJobDetail(param);
        }
    }

    if (name === 'history' && typeof initHistoryChartOnce === 'function') {
        initHistoryChartOnce();
    }
}

function setAuthTab(tab) {
    document.querySelectorAll('.authtab').forEach(function(b) {
        b.classList.toggle('active', b.dataset.authtab === tab);
    });
    document.getElementById('auth-login-panel').style.display = (tab === 'login') ? 'block' : 'none';
    document.getElementById('auth-register-panel').style.display = (tab === 'register') ? 'block' : 'none';
}

function setupUIEvents() {
    document.addEventListener('click', function(e) {
        const el = e.target.closest('[data-goto]');
        if (el) {
            e.preventDefault();
            const param = el.getAttribute('data-id') || null;
            showPage(el.dataset.goto, param);

            if (el.dataset.authtab) setAuthTab(el.dataset.authtab);
        }
    });

    document.getElementById('burger').addEventListener('click', function() {
        document.getElementById('navLinks').classList.toggle('is-open');
    });

    document.querySelectorAll('.authtab').forEach(function(b) {
        b.addEventListener('click', function() { setAuthTab(b.dataset.authtab); });
    });
}