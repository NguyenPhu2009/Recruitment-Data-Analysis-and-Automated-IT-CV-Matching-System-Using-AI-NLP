document.addEventListener('DOMContentLoaded', function () {
    checkAuthStatus();
    setupUIEvents();
    setupMatchEvents();
    setupAuthEvents();
});

window.addEventListener('load', function() {
    if (window.Chart) {
        initDashboardCharts();
    } else {
        console.warn('Chart.js chưa tải được — kiểm tra kết nối mạng.');
    }
});