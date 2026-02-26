// static/js/charts.js

/**
 * Инициализация графика активности на главной странице
 */
function initActivityChart() {
    const ctx = document.getElementById('activityChart');
    if (!ctx) return;

    // Получаем данные из data-атрибутов
    const days = JSON.parse(ctx.dataset.days || '[]');
    const loansData = JSON.parse(ctx.dataset.loans || '[]');
    const returnsData = JSON.parse(ctx.dataset.returns || '[]');

    if (!days.length) return;

    const chartCtx = ctx.getContext('2d');
    
    const gradient1 = chartCtx.createLinearGradient(0, 0, 0, 400);
    gradient1.addColorStop(0, 'rgba(54, 162, 235, 0.8)');
    gradient1.addColorStop(1, 'rgba(54, 162, 235, 0.2)');
    
    const gradient2 = chartCtx.createLinearGradient(0, 0, 0, 400);
    gradient2.addColorStop(0, 'rgba(40, 167, 69, 0.8)');
    gradient2.addColorStop(1, 'rgba(40, 167, 69, 0.2)');
    
    new Chart(chartCtx, {
        type: 'line',
        data: {
            labels: days,
            datasets: [
                {
                    label: 'Выдачи',
                    data: loansData,
                    borderColor: 'rgb(54, 162, 235)',
                    backgroundColor: gradient1,
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'Возвраты',
                    data: returnsData,
                    borderColor: 'rgb(40, 167, 69)',
                    backgroundColor: gradient2,
                    tension: 0.4,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        stepSize: 1
                    }
                }
            }
        }
    });
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    if (typeof Chart !== 'undefined') {
        initActivityChart();
    }
});