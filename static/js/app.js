// Главный JavaScript файл

let currentTaskId = null;
let websocket = null;
let currentPage = 1;
let perPage = 20;

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    updateCitiesPreview();
});

// Настройка обработчиков событий
function setupEventListeners() {
    // Форма парсинга
    document.getElementById('parse-form').addEventListener('submit', handleFormSubmit);
    
    // Поле ввода городов - обновление превью при вводе
    document.getElementById('cities-input').addEventListener('input', updateCitiesPreview);
    
    // Кнопка отмены
    document.getElementById('cancel-btn').addEventListener('click', cancelTask);
    
    // Кнопки результатов
    document.getElementById('download-btn').addEventListener('click', downloadExcel);
    document.getElementById('new-search-btn').addEventListener('click', newSearch);
}

// Парсинг введённых городов
function parseCitiesInput() {
    const input = document.getElementById('cities-input').value;
    if (!input.trim()) return [];
    
    // Разделители: запятая, точка с запятой, новая строка
    const cities = input
        .split(/[,;\n]+/)
        .map(city => city.trim())
        .filter(city => city.length > 0);
    
    // Убираем дубликаты (без учёта регистра)
    const seen = new Set();
    return cities.filter(city => {
        const lower = city.toLowerCase();
        if (seen.has(lower)) return false;
        seen.add(lower);
        return true;
    });
}

// Обновление превью городов
function updateCitiesPreview() {
    const cities = parseCitiesInput();
    const countEl = document.getElementById('cities-count');
    const previewEl = document.getElementById('cities-preview');
    
    countEl.textContent = `${cities.length} город(ов)`;
    
    if (cities.length === 0) {
        previewEl.innerHTML = '<span class="text-gray-400">Города появятся здесь...</span>';
        return;
    }
    
    // Показываем теги городов
    previewEl.innerHTML = cities.map(city => 
        `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800 m-0.5">${escapeHtml(city)}</span>`
    ).join('');
}

// Обработка отправки формы
async function handleFormSubmit(e) {
    e.preventDefault();
    
    const query = document.getElementById('query').value.trim();
    const cities = parseCitiesInput();
    
    if (!query || query.length < 2) {
        showError('Поисковый запрос должен содержать минимум 2 символа');
        return;
    }
    
    if (cities.length === 0) {
        showError('Введите хотя бы один город');
        return;
    }
    
    // Отключение кнопки
    const submitBtn = document.getElementById('submit-btn');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<svg class="animate-spin -ml-1 mr-2 h-4 w-4 text-white inline" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>Запуск...';
    
    try {
        const response = await fetch('/api/v1/parse', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: query,
                cities: cities
            })
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Ошибка создания задачи');
        }
        
        const data = await response.json();
        currentTaskId = data.task_id;
        
        // Показываем секцию прогресса
        showProgressSection();
        
        // Подключаемся к WebSocket
        connectWebSocket(currentTaskId);
        
        // Запускаем polling на случай если WebSocket не работает
        startPolling(currentTaskId);
        
    } catch (error) {
        showError('Ошибка: ' + error.message);
        submitBtn.disabled = false;
        submitBtn.textContent = 'Начать парсинг';
    }
}

// Показать секцию прогресса
function showProgressSection() {
    document.getElementById('search-section').classList.add('hidden');
    document.getElementById('progress-section').classList.remove('hidden');
    document.getElementById('results-section').classList.add('hidden');
}

// Подключение к WebSocket
function connectWebSocket(taskId) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/tasks/${taskId}`;
    
    try {
        websocket = new WebSocket(wsUrl);
        
        websocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            updateProgress(data);
            
            // Если задача завершена, загружаем результаты
            if (data.status === 'completed') {
                stopPolling();
                loadResults(taskId);
            } else if (data.status === 'failed' || data.status === 'cancelled') {
                stopPolling();
                showError(data.message || 'Задача завершена с ошибкой');
            }
        };
        
        websocket.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
        
        websocket.onclose = () => {
            console.log('WebSocket closed');
        };
    } catch (error) {
        console.error('WebSocket connection error:', error);
    }
}

// Обновление прогресса
function updateProgress(data) {
    // Прогресс-бар
    const progress = data.progress || 0;
    document.getElementById('progress-bar').style.width = `${progress}%`;
    document.getElementById('progress-percent').textContent = `${progress}%`;
    
    // Текущий город
    document.getElementById('current-city').textContent = data.current_city || '-';
    
    // Прогресс по городам
    const cityProgress = `${data.current_city_index || 0} / ${data.total_cities || 0}`;
    document.getElementById('city-progress').textContent = cityProgress;
    
    // Прогресс по страницам
    const pageProgress = `${data.current_page || 0} / ${data.total_pages || 0}`;
    document.getElementById('page-progress').textContent = pageProgress;
    
    // Прогресс по фирмам
    const firmsProgress = `${data.firms_processed || 0} / ${data.firms_total || 0}`;
    document.getElementById('firms-progress').textContent = firmsProgress;
    
    // Сообщение
    if (data.message) {
        document.getElementById('progress-message').textContent = data.message;
    }
}

// Polling для прогресса (fallback)
let pollingInterval = null;

function startPolling(taskId) {
    pollingInterval = setInterval(async () => {
        try {
            const response = await fetch(`/api/v1/tasks/${taskId}`);
            if (response.ok) {
                const data = await response.json();
                updateProgress(data);
                
                if (data.status === 'completed') {
                    stopPolling();
                    loadResults(taskId);
                } else if (data.status === 'failed' || data.status === 'cancelled') {
                    stopPolling();
                    showError(data.message || 'Задача завершена с ошибкой');
                }
            }
        } catch (error) {
            console.error('Polling error:', error);
        }
    }, 2000);
}

function stopPolling() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
        pollingInterval = null;
    }
    if (websocket) {
        websocket.close();
        websocket = null;
    }
}

// Отмена задачи
async function cancelTask() {
    if (!currentTaskId) return;
    
    try {
        const response = await fetch(`/api/v1/tasks/${currentTaskId}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            stopPolling();
            showError('Задача отменена');
            setTimeout(() => {
                newSearch();
            }, 2000);
        }
    } catch (error) {
        showError('Ошибка отмены задачи: ' + error.message);
    }
}

// Загрузка результатов
async function loadResults(taskId, page = 1) {
    try {
        const response = await fetch(`/api/v1/tasks/${taskId}/results?page=${page}&per_page=${perPage}`);
        
        if (!response.ok) {
            throw new Error('Ошибка загрузки результатов');
        }
        
        const data = await response.json();
        currentPage = page;
        
        // Показываем секцию результатов
        document.getElementById('progress-section').classList.add('hidden');
        document.getElementById('results-section').classList.remove('hidden');
        
        // Обновляем счетчик
        document.getElementById('results-count').textContent = `Найдено: ${data.total_count} компаний`;
        
        // Рендерим таблицу
        renderTable(data.firms);
        
        // Рендерим пагинацию
        renderPagination(data.page, data.total_pages, taskId);
        
    } catch (error) {
        showError('Ошибка загрузки результатов: ' + error.message);
    }
}

// Рендеринг таблицы
function renderTable(firms) {
    const tbody = document.getElementById('results-tbody');
    tbody.innerHTML = '';
    
    if (firms.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="px-6 py-4 text-center text-gray-500">Нет данных</td></tr>';
        return;
    }
    
    firms.forEach(firm => {
        const row = document.createElement('tr');
        row.className = 'hover:bg-gray-50';
        
        const socialLinks = [
            firm.social.vk ? 'VK' : '',
            firm.social.youtube ? 'YouTube' : '',
            firm.social.ok ? 'OK' : '',
            firm.social.telegram ? 'Telegram' : '',
            firm.social.whatsapp ? 'WhatsApp' : ''
        ].filter(Boolean).join(', ') || '-';
        
        row.innerHTML = `
            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-900">${escapeHtml(firm.city)}</td>
            <td class="px-6 py-4 text-sm text-gray-500">${escapeHtml(firm.address)}</td>
            <td class="px-6 py-4 text-sm text-gray-500">${escapeHtml(firm.phones.join(', ') || '-')}</td>
            <td class="px-6 py-4 text-sm text-gray-500">${escapeHtml(firm.email || '-')}</td>
            <td class="px-6 py-4 text-sm">
                ${firm.website ? `<a href="${firm.website}" target="_blank" class="text-blue-600 hover:underline">${escapeHtml(truncateUrl(firm.website))}</a>` : '-'}
            </td>
            <td class="px-6 py-4 text-sm text-gray-500">${escapeHtml(socialLinks)}</td>
        `;
        
        tbody.appendChild(row);
    });
}

// Сокращение URL для отображения
function truncateUrl(url) {
    try {
        const parsed = new URL(url);
        return parsed.hostname + (parsed.pathname !== '/' ? parsed.pathname : '');
    } catch {
        return url.length > 30 ? url.substring(0, 30) + '...' : url;
    }
}

// Рендеринг пагинации
function renderPagination(currentPage, totalPages, taskId) {
    const pagination = document.getElementById('pagination');
    pagination.innerHTML = '';
    
    if (totalPages <= 1) return;
    
    // Кнопка "Предыдущая"
    const prevBtn = document.createElement('button');
    prevBtn.className = 'px-3 py-1 border rounded-md hover:bg-gray-100 disabled:opacity-50 disabled:cursor-not-allowed';
    prevBtn.textContent = '← Назад';
    prevBtn.disabled = currentPage === 1;
    prevBtn.addEventListener('click', () => loadResults(taskId, currentPage - 1));
    pagination.appendChild(prevBtn);
    
    // Номера страниц
    const maxButtons = 7;
    let startPage = Math.max(1, currentPage - Math.floor(maxButtons / 2));
    let endPage = Math.min(totalPages, startPage + maxButtons - 1);
    
    if (endPage - startPage < maxButtons - 1) {
        startPage = Math.max(1, endPage - maxButtons + 1);
    }
    
    if (startPage > 1) {
        const firstBtn = document.createElement('button');
        firstBtn.className = 'px-3 py-1 border rounded-md hover:bg-gray-100';
        firstBtn.textContent = '1';
        firstBtn.addEventListener('click', () => loadResults(taskId, 1));
        pagination.appendChild(firstBtn);
        
        if (startPage > 2) {
            const ellipsis = document.createElement('span');
            ellipsis.className = 'px-2 py-1 text-gray-500';
            ellipsis.textContent = '...';
            pagination.appendChild(ellipsis);
        }
    }
    
    for (let i = startPage; i <= endPage; i++) {
        const pageBtn = document.createElement('button');
        pageBtn.className = `px-3 py-1 border rounded-md ${i === currentPage ? 'bg-blue-600 text-white border-blue-600' : 'hover:bg-gray-100'}`;
        pageBtn.textContent = i;
        pageBtn.addEventListener('click', () => loadResults(taskId, i));
        pagination.appendChild(pageBtn);
    }
    
    if (endPage < totalPages) {
        if (endPage < totalPages - 1) {
            const ellipsis = document.createElement('span');
            ellipsis.className = 'px-2 py-1 text-gray-500';
            ellipsis.textContent = '...';
            pagination.appendChild(ellipsis);
        }
        
        const lastBtn = document.createElement('button');
        lastBtn.className = 'px-3 py-1 border rounded-md hover:bg-gray-100';
        lastBtn.textContent = totalPages;
        lastBtn.addEventListener('click', () => loadResults(taskId, totalPages));
        pagination.appendChild(lastBtn);
    }
    
    // Кнопка "Следующая"
    const nextBtn = document.createElement('button');
    nextBtn.className = 'px-3 py-1 border rounded-md hover:bg-gray-100 disabled:opacity-50 disabled:cursor-not-allowed';
    nextBtn.textContent = 'Вперёд →';
    nextBtn.disabled = currentPage === totalPages;
    nextBtn.addEventListener('click', () => loadResults(taskId, currentPage + 1));
    pagination.appendChild(nextBtn);
}

// Скачать Excel
function downloadExcel() {
    if (!currentTaskId) return;
    
    window.location.href = `/api/v1/tasks/${currentTaskId}/download`;
}

// Новый поиск
function newSearch() {
    currentTaskId = null;
    stopPolling();
    
    document.getElementById('parse-form').reset();
    document.getElementById('cities-preview').innerHTML = '<span class="text-gray-400">Города появятся здесь...</span>';
    document.getElementById('cities-count').textContent = '0 город(ов)';
    document.getElementById('search-section').classList.remove('hidden');
    document.getElementById('progress-section').classList.add('hidden');
    document.getElementById('results-section').classList.add('hidden');
    document.getElementById('submit-btn').disabled = false;
    document.getElementById('submit-btn').textContent = 'Начать парсинг';
    hideError();
}

// Показать ошибку
function showError(message) {
    const alert = document.getElementById('error-alert');
    const messageEl = document.getElementById('error-message');
    messageEl.textContent = message;
    alert.classList.remove('hidden');
    
    setTimeout(() => {
        hideError();
    }, 5000);
}

// Скрыть ошибку
function hideError() {
    document.getElementById('error-alert').classList.add('hidden');
}

// Экранирование HTML
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
