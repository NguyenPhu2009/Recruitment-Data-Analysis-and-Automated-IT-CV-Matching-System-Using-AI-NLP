if (window.Chart) {
    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.color = '#55676A';
    Chart.defaults.font.size = 12;
}

let skillsChart, salaryChart, jobTypeChart, citiesChart;

async function initDashboardCharts() {
    if (!window.Chart || !document.getElementById('chartSkills')) return;

    let skillsData = { labels: [], values: [] };
    let salaryData = { labels: [], values: [] };
    let typeData = { labels: [], values: [] };
    let cityData = { labels: [], values: [] };

    try {
        const [resSkills, resSalary, resType, resCity] = await Promise.all([
            fetch('/api/dashboard/top-skills').catch(() => null),
            fetch('/api/dashboard/salary-by-level').catch(() => null),
            fetch('/api/dashboard/job-type-distribution').catch(() => null),
            fetch('/api/dashboard/top-locations').catch(() => null)
        ]);

        if (resSkills && resSkills.ok) {
            const data = await resSkills.json();
            if (data.top_skills && data.top_skills.length > 0) {
                skillsData.labels = data.top_skills.map(item => item.skill_name);
                skillsData.values = data.top_skills.map(item => item.job_count);
            }
        }

        if (resSalary && resSalary.ok) {
            const data = await resSalary.json();
            if (data.salary_by_level && data.salary_by_level.length > 0) {
                salaryData.labels = data.salary_by_level.map(item => item.job_level);
                salaryData.values = data.salary_by_level.map(item => item.avg_salary_million_vnd);
            }
        }

        if (resType && resType.ok) {
            const data = await resType.json();
            if (data.job_type_distribution && data.job_type_distribution.length > 0) {
                typeData.labels = data.job_type_distribution.map(item => item.job_type);
                typeData.values = data.job_type_distribution.map(item => item.count);
            }
        }

        if (resCity && resCity.ok) {
            const data = await resCity.json();
            if (data.top_locations && data.top_locations.length > 0) {
                cityData.labels = data.top_locations.map(item => item.location);
                cityData.values = data.top_locations.map(item => item.count);
            }
        }
    } catch (error) {
        console.error('Lỗi kết nối API Dashboard:', error);
    }


    if(skillsChart) skillsChart.destroy();
    skillsChart = new Chart(document.getElementById('chartSkills'), {
        type: 'bar',
        data: { labels: skillsData.labels,
            datasets: [{ data: skillsData.values, backgroundColor: '#0B7A73', borderRadius: 4, barThickness: 12 }] },
        options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { x: { grid: { color: '#EEF1F0' } }, y: { grid: { display: false } } } }
    });

    if(salaryChart) salaryChart.destroy();
    salaryChart = new Chart(document.getElementById('chartSalary'), {
        type: 'bar',
        data: { labels: salaryData.labels,
            datasets: [{ data: salaryData.values, backgroundColor: '#5B5BC7', borderRadius: 6, maxBarThickness: 34 }] },
        options: { responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { grid: { color: '#EEF1F0' } }, x: { grid: { display: false } } } }
    });

    if(jobTypeChart) jobTypeChart.destroy();
    jobTypeChart = new Chart(document.getElementById('chartJobType'), {
        type: 'doughnut',
        data: {
            labels: typeData.labels,
            datasets: [{
                data: typeData.values,
                backgroundColor: [
                    '#E11D48',
                    '#F97316',
                    '#EAB308',
                    '#22C55E',
                    '#06B6D4',
                    '#3B82F6',
                    '#4F46E5',
                    '#A855F7',
                    '#EC4899',
                    '#64748B'
                ],
                borderWidth: 2,
                borderColor: '#ffffff',
                hoverOffset: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '62%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        boxWidth: 10,
                        boxHeight: 10,
                        padding: 14,
                        usePointStyle: true
                    }
                }
            }
        }
    });

    if(citiesChart) citiesChart.destroy();
    citiesChart = new Chart(document.getElementById('chartCities'), {
        type: 'bar',
        data: { labels: cityData.labels,
            datasets: [{ data: cityData.values, backgroundColor: '#25794C', borderRadius: 6, maxBarThickness: 34 }] },
        options: { responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { grid: { color: '#EEF1F0' } }, x: { grid: { display: false } } } }
    });
}