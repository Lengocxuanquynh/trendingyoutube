/**
 * YouTube Niche & Analyze Pro - Frontend Controller (ui/static/js/app.js)
 * Manages Tab Navigation, REST API communication, real-time polling, and UI feedback.
 */

// Global State
const state = {
  currentTab: 'tab-home',
  config: null,
  hunterTimer: null,
  activeHunterResults: [],
  lastSpyReport: null,
  currentHomeVideos: [],
  homeSortMode: 'views_desc',
  homeMinViews: 0,
  hunterSortKey: null,
  hunterSortAsc: false,
};

// Toast notification helper
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  const colors = {
    success: 'bg-emerald-950/90 border-emerald-500/50 text-emerald-200',
    error: 'bg-rose-950/90 border-rose-500/50 text-rose-200',
    warning: 'bg-amber-950/90 border-amber-500/50 text-amber-200',
    info: 'bg-slate-900/90 border-blue-500/50 text-blue-200',
  };

  const icons = {
    success: '✓',
    error: '✕',
    warning: '⚠',
    info: 'ℹ',
  };

  toast.className = `flex items-center gap-3 px-4 py-3 rounded-xl border backdrop-blur-md shadow-2xl transition-all duration-300 transform translate-y-2 opacity-0 text-sm ${colors[type] || colors.info}`;
  toast.innerHTML = `
    <span class="font-bold text-base">${icons[type] || '•'}</span>
    <span class="flex-1">${message}</span>
  `;

  container.appendChild(toast);
  requestAnimationFrame(() => {
    toast.classList.remove('translate-y-2', 'opacity-0');
  });

  setTimeout(() => {
    toast.classList.add('opacity-0', 'translate-y-2');
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// Copy to Clipboard
function copyToClipboard(text, successMsg = 'Đã sao chép vào bộ nhớ tạm!') {
  if (!text) return;
  navigator.clipboard.writeText(text).then(() => {
    showToast(successMsg, 'success');
  }).catch(() => {
    showToast('Lỗi khi sao chép!', 'error');
  });
}

// Format numbers
function formatNumber(num) {
  if (num === null || num === undefined) return '0';
  return Number(num).toLocaleString('vi-VN');
}

// Format duration seconds to MM:SS or HH:MM:SS
function formatDuration(sec) {
  if (!sec) return '0:00';
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  if (h > 0) {
    return `${h}:${m < 10 ? '0' : ''}${m}:${s < 10 ? '0' : ''}${s}`;
  }
  return `${m}:${s < 10 ? '0' : ''}${s}`;
}

// -------------------------------------------------------------------------
// Tab Navigation
// -------------------------------------------------------------------------

function switchTab(tabId) {
  // Hide all tabs
  document.querySelectorAll('.tab-content').forEach(el => {
    el.classList.add('hidden');
  });

  // Deactivate all nav items
  document.querySelectorAll('.nav-tab').forEach(el => {
    el.classList.remove('active');
  });

  // Show active tab
  const target = document.getElementById(tabId);
  if (target) {
    target.classList.remove('hidden');
  }

  // Activate nav button
  const navBtn = document.querySelector(`[data-tab="${tabId}"]`);
  if (navBtn) {
    navBtn.classList.add('active');
  }

  state.currentTab = tabId;

  // On tab switch lifecycle hooks
  if (tabId === 'tab-home') {
    loadHomepageTrending();
  } else if (tabId === 'tab-audio') {
    loadAudioTrends();
  } else if (tabId === 'tab-tracking') {
    loadTrackingChannels();
  } else if (tabId === 'tab-settings') {
    loadSettings();
  }
}

// -------------------------------------------------------------------------
// Tab 1: Trang Chủ Đề Xuất (Homepage)
// -------------------------------------------------------------------------

async function loadHomepageTrending(customQuery = null) {
  const region = document.getElementById('home-region-select')?.value || 'VN';
  const container = document.getElementById('home-videos-grid');
  const kwContainer = document.getElementById('home-hot-keywords');
  const statusLabel = document.getElementById('home-search-status-label');
  const clearBtn = document.getElementById('home-clear-search-btn');
  const searchInput = document.getElementById('home-search-input');

  if (!container) return;

  const query = customQuery !== null ? customQuery : (searchInput?.value.trim() || '');

  if (query) {
    if (searchInput) searchInput.value = query;
    if (statusLabel) statusLabel.textContent = `• Đang lọc: "${query}"`;
    if (clearBtn) clearBtn.classList.remove('hidden');
    container.innerHTML = `
      <div class="col-span-full py-16 text-center text-slate-400">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
        <p>Đang tìm kiếm video ngách "${query}" tại ${region} (0 Quota API)...</p>
      </div>
    `;
  } else {
    if (statusLabel) statusLabel.textContent = '';
    if (clearBtn) clearBtn.classList.add('hidden');
    container.innerHTML = `
      <div class="col-span-full py-16 text-center text-slate-400">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
        <p>Đang kéo dữ liệu xu hướng từ YouTube ${region} (0 Quota API)...</p>
      </div>
    `;
  }

  try {
    const url = `/api/homepage/trending?region=${region}&limit=18${query ? '&query=' + encodeURIComponent(query) : ''}`;
    const res = await fetch(url);
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    // Render Hot Keywords
    if (kwContainer && data.hot_keywords) {
      kwContainer.innerHTML = data.hot_keywords.map(item => {
        const word = Array.isArray(item) ? item[0] : (typeof item === 'string' ? item.split(',')[0].trim() : item);
        return `
          <button onclick="quickFilterFromPill('${word}')" 
            class="px-3 py-1 rounded-lg text-xs font-medium bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 border border-blue-500/20 transition-colors">
            # ${word}
          </button>
        `;
      }).join('');
    }

    // Save & sort videos
    state.currentHomeVideos = data.videos || [];
    sortAndRenderHomeVideos();

  } catch (err) {
    container.innerHTML = `<div class="col-span-full py-12 text-center text-rose-400">Lỗi: ${err.message}</div>`;
  }
}

function setHomeSort(mode) {
  state.homeSortMode = mode;
  // Update button active styles
  document.querySelectorAll('.home-sort-btn').forEach(btn => {
    btn.classList.remove('bg-blue-600', 'text-white', 'shadow-lg', 'shadow-blue-500/20', 'border-blue-400/30', 'font-bold');
    btn.classList.add('bg-slate-800', 'text-slate-300', 'hover:text-white', 'hover:bg-slate-700', 'border-slate-700/60', 'font-medium');
  });
  const activeBtn = document.getElementById(`btn-sort-${mode.replace('_', '-')}`);
  if (activeBtn) {
    activeBtn.classList.remove('bg-slate-800', 'text-slate-300', 'hover:text-white', 'hover:bg-slate-700', 'border-slate-700/60', 'font-medium');
    activeBtn.classList.add('bg-blue-600', 'text-white', 'shadow-lg', 'shadow-blue-500/20', 'border-blue-400/30', 'font-bold');
  }
  const select = document.getElementById('home-sort-select');
  if (select) select.value = mode;

  sortAndRenderHomeVideos();
}

function setHomeViewFilter(minViews) {
  state.homeMinViews = minViews;
  // Update threshold pill active styles
  document.querySelectorAll('.home-filter-btn').forEach(btn => {
    btn.classList.remove('bg-blue-500/20', 'text-blue-400', 'border-blue-500/30', 'font-bold');
    btn.classList.add('bg-slate-800/80', 'text-slate-400', 'hover:text-slate-200', 'border-slate-700/50', 'font-medium');
  });
  const activeBtn = document.getElementById(`filter-view-${minViews}`);
  if (activeBtn) {
    activeBtn.classList.remove('bg-slate-800/80', 'text-slate-400', 'hover:text-slate-200', 'border-slate-700/50', 'font-medium');
    activeBtn.classList.add('bg-blue-500/20', 'text-blue-400', 'border-blue-500/30', 'font-bold');
  }

  sortAndRenderHomeVideos();
}

function sortAndRenderHomeVideos() {
  if (!state.currentHomeVideos || state.currentHomeVideos.length === 0) {
    renderHomeVideos([]);
    return;
  }
  const sortMode = state.homeSortMode || document.getElementById('home-sort-select')?.value || 'views_desc';
  const minViews = state.homeMinViews || 0;

  // 1. Lọc theo mốc view tối thiểu
  let filtered = state.currentHomeVideos.filter(v => (v.view_count || 0) >= minViews);

  // 2. Sắp xếp theo chế độ
  if (sortMode === 'views_desc') {
    filtered.sort((a, b) => (b.view_count || 0) - (a.view_count || 0));
  } else if (sortMode === 'views_asc') {
    filtered.sort((a, b) => (a.view_count || 0) - (b.view_count || 0));
  } else if (sortMode === 'newest') {
    filtered.sort((a, b) => (b.published_date || '').localeCompare(a.published_date || ''));
  }

  renderHomeVideos(filtered);
}

function renderHomeVideos(videos) {
  const container = document.getElementById('home-videos-grid') || document.getElementById('home-trending-container');
  if (!container) return;

  if (!videos || videos.length === 0) {
    container.innerHTML = `<div class="col-span-full py-12 text-center text-slate-400">Không tìm thấy video nào.</div>`;
    return;
  }

  container.innerHTML = videos.map((v, idx) => {
    let topBadge = '';
    if (idx === 0) {
      topBadge = `<span class="absolute top-2 left-2 px-2 py-0.5 rounded-md bg-amber-500 text-slate-950 text-[11px] font-black tracking-wider shadow-lg flex items-center gap-1">👑 #1 TOP VIEW</span>`;
    } else if (idx === 1) {
      topBadge = `<span class="absolute top-2 left-2 px-2 py-0.5 rounded-md bg-slate-300 text-slate-950 text-[11px] font-bold shadow-md">🥈 #2 TOP VIEW</span>`;
    } else if (idx === 2) {
      topBadge = `<span class="absolute top-2 left-2 px-2 py-0.5 rounded-md bg-amber-700 text-white text-[11px] font-bold shadow-md">🥉 #3 TOP VIEW</span>`;
    }

    return `
      <div class="glass-card rounded-2xl overflow-hidden flex flex-col group hover:-translate-y-1 transition-all duration-200 border border-slate-800 hover:border-blue-500/40">
        <div class="relative aspect-video overflow-hidden bg-slate-900">
          <img src="${v.thumbnail_url}" alt="${v.title}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" loading="lazy">
          ${topBadge}
          <span class="absolute bottom-2 right-2 px-2 py-0.5 rounded-md bg-black/80 text-[11px] font-mono font-medium text-white backdrop-blur-sm">
            ${v.upload_date_formatted || 'Mới'}
          </span>
        </div>
        <div class="p-4 flex-1 flex flex-col justify-between">
          <div>
            <h3 class="text-sm font-semibold line-clamp-2 text-slate-100 group-hover:text-blue-400 transition-colors mb-1.5" title="${v.title}">
              ${v.title}
            </h3>
            <p class="text-xs text-slate-400 flex items-center gap-1.5 mb-3">
              <span class="w-2 h-2 rounded-full bg-blue-500"></span>
              <span class="truncate">${v.channel_name || 'Kênh YouTube'}</span>
            </p>
          </div>
          <div class="pt-3 border-t border-slate-700/50 flex items-center justify-between">
            <span class="text-xs font-bold text-emerald-400 flex items-center gap-1 font-mono">
              👁️ ${formatNumber(v.view_count)} views
            </span>
            <div class="flex gap-1.5">
              <button onclick="quickSpyVideo('${v.video_id}')" class="px-2.5 py-1 text-xs rounded-lg bg-slate-800 hover:bg-blue-600 text-slate-200 hover:text-white transition-colors" title="Phân tích kênh này">
                Spy 🕵️
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

function quickFilterFromPill(keyword) {
  const input = document.getElementById('home-search-input');
  if (input) input.value = keyword;
  loadHomepageTrending(keyword);
}

function quickSearchNiche(keyword) {
  switchTab('tab-hunter');
  const input = document.getElementById('hunter-seed-keyword');
  if (input) {
    input.value = keyword;
    startAutoHunter();
  }
}

function executeHomeSearch() {
  const input = document.getElementById('home-search-input');
  const query = input?.value.trim();
  if (!query) {
    showToast('Vui lòng gõ từ khóa ngách cần tìm kiếm!', 'warning');
    input?.focus();
    return;
  }
  loadHomepageTrending(query);
}

function executeHuntFromHome() {
  const input = document.getElementById('home-search-input');
  const query = input?.value.trim();
  if (!query) {
    showToast('Vui lòng gõ từ khóa ngách để bắt đầu săn kênh!', 'warning');
    input?.focus();
    return;
  }
  quickSearchNiche(query);
}

function clearHomeSearch() {
  const input = document.getElementById('home-search-input');
  if (input) input.value = '';
  loadHomepageTrending('');
}



function quickSpyVideo(videoId) {
  switchTab('tab-spy');
  const input = document.getElementById('spy-channel-input');
  if (input) {
    input.value = `https://www.youtube.com/watch?v=${videoId}`;
    analyzeCompetitor();
  }
}

// -------------------------------------------------------------------------
// Tab 2: Tìm Kênh & Săn Ngách (Auto-Hunter)
// -------------------------------------------------------------------------

async function startAutoHunter() {
  const seed = document.getElementById('hunter-seed-keyword')?.value.trim();
  const targetCount = parseInt(document.getElementById('hunter-target-count')?.value || 10);
  const minSubs = parseInt(document.getElementById('hunter-min-subs')?.value || 0);
  const maxSubs = parseInt(document.getElementById('hunter-max-subs')?.value || 10000000);
  const minRatio = parseFloat(document.getElementById('hunter-min-ratio')?.value || 0.0);
  const minViewsDay = parseFloat(document.getElementById('hunter-min-views-day')?.value || 0.0);

  if (!seed) {
    showToast('Vui lòng nhập từ khóa ngách cần săn!', 'warning');
    return;
  }

  // Update UI state
  const btnStart = document.getElementById('hunter-btn-start');
  const btnStop = document.getElementById('hunter-btn-stop');
  const progBox = document.getElementById('hunter-progress-box');
  
  if (btnStart) btnStart.disabled = true;
  if (btnStop) btnStop.classList.remove('hidden');
  if (progBox) progBox.classList.remove('hidden');

  try {
    const res = await fetch('/api/hunter/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        seed_keyword: seed,
        target_count: targetCount,
        min_subs: minSubs,
        max_subs: maxSubs,
        min_view_sub_ratio: minRatio,
        min_views_per_day: minViewsDay,
      }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    showToast('Đang tiến hành Auto Săn Ngách...', 'info');
    pollHunterStatus();

  } catch (err) {
    showToast(err.message, 'error');
    if (btnStart) btnStart.disabled = false;
    if (btnStop) btnStop.classList.add('hidden');
    if (progBox) progBox.classList.add('hidden');
  }
}

function pollHunterStatus() {
  if (state.hunterTimer) clearInterval(state.hunterTimer);

  state.hunterTimer = setInterval(async () => {
    try {
      const res = await fetch('/api/hunter/status');
      const data = await res.json();

      const prog = data.progress;
      if (prog) {
        document.getElementById('hunter-prog-text').textContent = prog.status_message || '';
        document.getElementById('hunter-prog-bar').style.width = `${prog.progress_percent || 0}%`;
        document.getElementById('hunter-prog-count').textContent = `${prog.found_channels || 0} / ${prog.target_channels || 0} Kênh`;
      }

      if (!data.is_running) {
        clearInterval(state.hunterTimer);
        document.getElementById('hunter-btn-start').disabled = false;
        document.getElementById('hunter-btn-stop').classList.add('hidden');

        if (data.error) {
          showToast(`Lỗi Auto Săn Ngách: ${data.error}`, 'error');
        } else if (data.results && data.results.length > 0) {
          state.activeHunterResults = data.results;
          renderHunterResults(data.results);
          showToast(`Hoàn tất săn ngách! Tìm thấy ${data.results.length} kênh đạt chuẩn.`, 'success');
        } else {
          showToast('Đã kết thúc hoặc không tìm thấy kênh nào khớp tiêu chí lọc.', 'warning');
        }
      }
    } catch (e) {
      clearInterval(state.hunterTimer);
    }
  }, 1000);
}

async function stopAutoHunter() {
  await fetch('/api/hunter/stop', { method: 'POST' });
  showToast('Đã gửi lệnh dừng săn ngách...', 'info');
}

function renderHunterResults(channels) {
  const tbody = document.getElementById('hunter-results-tbody');
  const exportBtn = document.getElementById('hunter-btn-export');
  if (!tbody) return;

  if (exportBtn) exportBtn.classList.remove('hidden');

  tbody.innerHTML = channels.map((c, i) => {
    const chName = c.channel_name || c.title || 'Kênh YouTube';
    const avatar = c.avatar_url || c.thumbnail_url || 'https://via.placeholder.com/40';
    const subs = c.total_subscribers ?? c.total_subs ?? 0;
    const views = c.total_views ?? 0;
    const ratio = Number(c.view_sub_ratio ?? c.view_to_sub_ratio ?? 0);
    const vpd = c.views_per_day ?? 0;
    const statusLabel = c.status_label || 'Bình thường';
    const statusColor = c.status_color || '#3b82f6';

    return `
    <tr class="border-b border-slate-800 hover:bg-slate-800/40 transition-colors">
      <td class="p-4 text-center font-mono text-xs text-slate-500">${i + 1}</td>
      <td class="p-4">
        <div class="flex items-center gap-3">
          <img src="${avatar}" class="w-10 h-10 rounded-full object-cover bg-slate-800" onerror="this.src='https://via.placeholder.com/40'">
          <div>
            <a href="https://www.youtube.com/channel/${c.channel_id}" target="_blank" class="font-semibold text-slate-100 hover:text-blue-400 transition-colors block text-sm">
              ${chName}
            </a>
            <span class="text-xs text-slate-400 font-mono">${c.channel_id}</span>
          </div>
        </div>
      </td>
      <td class="p-4 text-right font-mono font-medium">${formatNumber(subs)}</td>
      <td class="p-4 text-right font-mono text-slate-300">${formatNumber(views)}</td>
      <td class="p-4 text-center">
        <span class="inline-block px-2.5 py-1 rounded-md text-xs font-bold ${ratio >= 10 ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-slate-800 text-slate-300'}">
          ${ratio.toFixed(1)}x
        </span>
      </td>
      <td class="p-4 text-right font-mono text-xs text-blue-400">${formatNumber(vpd)}</td>
      <td class="p-4 text-center">
        <span class="px-2.5 py-1 rounded-full text-xs font-semibold" style="background: ${statusColor}22; color: ${statusColor}; border: 1px solid ${statusColor}44;">
          ${statusLabel}
        </span>
      </td>
      <td class="p-4 text-center">
        <div class="flex items-center justify-center gap-2">
          <button onclick="quickSpyChannel('${c.channel_id}')" class="px-2.5 py-1 text-xs rounded-lg bg-blue-600/20 hover:bg-blue-600 text-blue-300 hover:text-white transition-colors">
            Spy 📊
          </button>
          <button onclick="quickTrackChannel('${c.channel_id}', '${chName.replace(/'/g, "\\'")}')" class="px-2.5 py-1 text-xs rounded-lg bg-emerald-600/20 hover:bg-emerald-600 text-emerald-300 hover:text-white transition-colors">
            Theo Dõi 🕵️
          </button>
        </div>
      </td>
    </tr>
  `;
  }).join('');
}

function sortHunterTable(columnKey) {
  if (!state.activeHunterResults || state.activeHunterResults.length === 0) return;

  if (state.hunterSortKey === columnKey) {
    state.hunterSortAsc = !state.hunterSortAsc;
  } else {
    state.hunterSortKey = columnKey;
    state.hunterSortAsc = false; // Mặc định từ cao xuống thấp
  }

  // Update arrow indicators on headers
  ['subscribers', 'views', 'ratio', 'views_day'].forEach(k => {
    const el = document.getElementById(`th-sort-${k}`);
    if (el) el.textContent = '↕';
  });
  const activeTh = document.getElementById(`th-sort-${columnKey}`);
  if (activeTh) {
    activeTh.textContent = state.hunterSortAsc ? '▲' : '▼';
  }

  state.activeHunterResults.sort((a, b) => {
    let valA = 0;
    let valB = 0;
    if (columnKey === 'subscribers') {
      valA = Number(a.total_subscribers ?? a.total_subs ?? 0);
      valB = Number(b.total_subscribers ?? b.total_subs ?? 0);
    } else if (columnKey === 'views') {
      valA = Number(a.total_views ?? 0);
      valB = Number(b.total_views ?? 0);
    } else if (columnKey === 'ratio') {
      valA = Number(a.view_sub_ratio ?? a.view_to_sub_ratio ?? 0);
      valB = Number(b.view_sub_ratio ?? b.view_to_sub_ratio ?? 0);
    } else if (columnKey === 'views_day') {
      valA = Number(a.views_per_day ?? 0);
      valB = Number(b.views_per_day ?? 0);
    }
    return state.hunterSortAsc ? valA - valB : valB - valA;
  });

  renderHunterResults(state.activeHunterResults);
  const dirLabel = state.hunterSortAsc ? 'từ thấp lên cao 📈' : 'từ cao xuống thấp 🔥';
  showToast(`Đã sắp xếp kênh ${dirLabel}`, 'info');
}

async function exportHunterCSV() {
  if (!state.activeHunterResults || state.activeHunterResults.length === 0) {
    showToast('Không có dữ liệu kênh để xuất!', 'warning');
    return;
  }
  try {
    const res = await fetch('/api/hunter/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channels: state.activeHunterResults }),
    });
    const data = await res.json();
    if (data.success) {
      showToast(`Đã xuất file thành công: ${data.filename}`, 'success');
    }
  } catch (err) {
    showToast('Lỗi xuất file CSV', 'error');
  }
}

// -------------------------------------------------------------------------
// Tab 3: Phân Tích Đối Thủ (Spy Tab)
// -------------------------------------------------------------------------

function quickSpyChannel(channelId) {
  switchTab('tab-spy');
  const input = document.getElementById('spy-channel-input');
  if (input) {
    input.value = `https://www.youtube.com/channel/${channelId}`;
    analyzeCompetitor();
  }
}

async function analyzeCompetitor() {
  const input = document.getElementById('spy-channel-input')?.value.trim();
  const maxVideos = parseInt(document.getElementById('spy-max-videos')?.value || 30);
  const container = document.getElementById('spy-results-view');
  const btn = document.getElementById('spy-btn-analyze');

  if (!input) {
    showToast('Vui lòng nhập Link kênh, @handle hoặc Link video đối thủ!', 'warning');
    return;
  }

  if (btn) btn.disabled = true;
  if (container) {
    container.classList.remove('hidden');
    container.innerHTML = `
      <div class="py-20 text-center text-slate-400">
        <div class="inline-block animate-spin rounded-full h-10 w-10 border-4 border-blue-500 border-t-transparent mb-4"></div>
        <h4 class="text-lg font-semibold text-slate-200 mb-1">Đang bóc tách 30 video đối thủ...</h4>
        <p class="text-sm">Tính toán tần suất ra video, nhịp view 5 video gần nhất và chỉ số vàng.</p>
      </div>
    `;
  }

  try {
    const res = await fetch('/api/spy/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel_input: input, max_videos: maxVideos }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    state.lastSpyReport = data.report;
    renderSpyReport(data.report);
    showToast(`Phân tích thành công kênh: ${data.report.channel_name}`, 'success');

  } catch (err) {
    showToast(err.message, 'error');
    if (container) {
      container.innerHTML = `<div class="p-8 text-center text-rose-400">Lỗi phân tích: ${err.message}</div>`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderSpyReport(r) {
  const container = document.getElementById('spy-results-view');
  if (!container) return;

  container.innerHTML = `
    <!-- Channel Header Card -->
    <div class="glass-card rounded-2xl p-6 mb-6">
      <div class="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 pb-6 border-b border-slate-800">
        <div>
          <div class="flex items-center gap-3 mb-1">
            <h2 class="text-2xl font-bold text-white">${r.channel_name}</h2>
            <span class="px-3 py-1 rounded-full text-xs font-bold" style="background: ${r.status_color}22; color: ${r.status_color}; border: 1px solid ${r.status_color}44;">
              ${r.status_label}
            </span>
          </div>
          <p class="text-xs text-slate-400 font-mono">${r.channel_id} • Tham gia: ${r.channel_created_at ? r.channel_created_at.substring(0, 10) : 'N/A'}</p>
          <p class="text-xs text-slate-300 mt-2 italic">${r.status_reason}</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button onclick="forwardToAIEval()" class="px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white font-medium text-xs flex items-center gap-1.5 transition-colors">
            🤖 AI Thẩm Định Faceless
          </button>
          <button onclick="forwardToSEOCleaner()" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs flex items-center gap-1.5 transition-colors">
            📈 Lọc Rác SEO 3 Tầng
          </button>
          <button onclick="exportSpyCSV()" class="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs transition-colors">
            Xuất CSV 📥
          </button>
        </div>
      </div>

      <!-- Quick Metrics Grid -->
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-4 pt-6">
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Subscribers</span>
          <span class="text-lg font-bold font-mono text-white">${formatNumber(r.total_subscribers)}</span>
        </div>
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Tổng Views</span>
          <span class="text-lg font-bold font-mono text-white">${formatNumber(r.total_views)}</span>
        </div>
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Tổng Video</span>
          <span class="text-lg font-bold font-mono text-white">${formatNumber(r.total_videos)}</span>
        </div>
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Avg View 5 Video Gần</span>
          <span class="text-lg font-bold font-mono text-emerald-400">${formatNumber(Math.round(r.avg_recent_views_5))}</span>
        </div>
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Tần Suất Ra Video</span>
          <span class="text-lg font-bold font-mono text-blue-400">${r.publishing_frequency_days} ngày / video</span>
        </div>
        <div class="bg-slate-900/60 p-3.5 rounded-xl border border-slate-800">
          <span class="text-xs text-slate-400 block mb-1">Video Mới Nhất Cách</span>
          <span class="text-lg font-bold font-mono text-amber-400">${r.days_since_last_upload} ngày trước</span>
        </div>
      </div>
    </div>

    <!-- 30 Recent Videos Table -->
    <div class="glass-card rounded-2xl overflow-hidden">
      <div class="p-5 border-b border-slate-800 flex items-center justify-between">
        <h3 class="font-bold text-base text-white">Lịch Sử ${r.recent_videos.length} Video Gần Nhất</h3>
        <span class="text-xs text-slate-400">Đã sắp xếp từ mới nhất đến cũ hơn</span>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="bg-slate-900/70 text-slate-400 uppercase text-[11px] font-semibold border-b border-slate-800">
            <tr>
              <th class="p-3.5 text-center w-12">#</th>
              <th class="p-3.5">Video</th>
              <th onclick="sortSpyVideos('views')" class="p-3.5 text-right cursor-pointer hover:text-blue-400 select-none transition-colors" title="Bấm để sắp xếp từ Cao xuống Thấp / Thấp lên Cao">
                Lượt Xem <span id="th-spy-views" class="text-[10px] text-slate-500">↕</span>
              </th>
              <th class="p-3.5 text-center">Thời Lượng</th>
              <th onclick="sortSpyVideos('date')" class="p-3.5 text-center cursor-pointer hover:text-blue-400 select-none transition-colors" title="Bấm để sắp xếp theo Ngày Đăng">
                Ngày Đăng <span id="th-spy-date" class="text-[10px] text-slate-500">↕</span>
              </th>
              <th class="p-3.5">Thẻ Tags</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-800">
            ${r.recent_videos.map((v, i) => `
              <tr class="hover:bg-slate-800/30 transition-colors">
                <td class="p-3.5 text-center font-mono text-xs text-slate-500">${i + 1}</td>
                <td class="p-3.5 max-w-md">
                  <div class="flex items-center gap-3">
                    <img src="${v.thumbnail_url || 'https://via.placeholder.com/80x45'}" class="w-16 h-9 rounded-lg object-cover bg-slate-800 shrink-0">
                    <a href="${v.video_url}" target="_blank" class="font-medium text-slate-200 hover:text-blue-400 line-clamp-2 transition-colors">
                      ${v.title}
                    </a>
                  </div>
                </td>
                <td class="p-3.5 text-right font-mono font-bold text-emerald-400">${formatNumber(v.view_count)}</td>
                <td class="p-3.5 text-center font-mono text-xs text-slate-400">${formatDuration(v.duration_seconds)}</td>
                <td class="p-3.5 text-center text-xs text-slate-400">${v.published_date_formatted || v.published_at.substring(0, 10)}</td>
                <td class="p-3.5 max-w-xs">
                  <div class="flex flex-wrap gap-1">
                    ${(v.tags || []).slice(0, 3).map(t => `<span class="px-1.5 py-0.5 rounded bg-slate-800 text-[11px] text-slate-400 truncate max-w-[100px]">${t}</span>`).join('')}
                    ${(v.tags && v.tags.length > 3) ? `<span class="text-[10px] text-slate-500">+${v.tags.length - 3}</span>` : ''}
                  </div>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function exportSpyCSV() {
  if (!state.lastSpyReport) return;
  try {
    const res = await fetch('/api/spy/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report: state.lastSpyReport }),
    });
    const data = await res.json();
    if (data.success) {
      showToast(`Đã xuất báo cáo CSV: ${data.filename}`, 'success');
    }
  } catch (err) {
    showToast('Lỗi xuất file CSV', 'error');
  }
}

function sortSpyVideos(col) {
  if (!state.lastSpyReport || !state.lastSpyReport.recent_videos || state.lastSpyReport.recent_videos.length === 0) return;

  if (state.spySortCol === col) {
    state.spySortAsc = !state.spySortAsc;
  } else {
    state.spySortCol = col;
    state.spySortAsc = false; // default high to low
  }

  state.lastSpyReport.recent_videos.sort((a, b) => {
    if (col === 'views') {
      return state.spySortAsc ? (a.view_count || 0) - (b.view_count || 0) : (b.view_count || 0) - (a.view_count || 0);
    } else if (col === 'date') {
      const dA = a.published_date_formatted || a.published_at || '';
      const dB = b.published_date_formatted || b.published_at || '';
      return state.spySortAsc ? dA.localeCompare(dB) : dB.localeCompare(dA);
    }
    return 0;
  });

  renderSpyReport(state.lastSpyReport);
  const dir = state.spySortAsc ? 'từ thấp lên cao 📈' : 'từ cao xuống thấp 🔥';
  showToast(`Đã sắp xếp danh sách video ${dir}`, 'info');
}

function forwardToAIEval() {
  if (!state.lastSpyReport) return;
  switchTab('tab-ai');
  executeAIEvaluation(state.lastSpyReport);
}

function forwardToSEOCleaner() {
  if (!state.lastSpyReport) return;
  switchTab('tab-seo');
  const allTags = [];
  const allTitles = [];
  state.lastSpyReport.recent_videos.forEach(v => {
    if (v.title) allTitles.push(v.title);
    if (v.tags) allTags.push(...v.tags);
  });
  document.getElementById('seo-topic-input').value = state.lastSpyReport.channel_name;
  document.getElementById('seo-tags-input').value = allTags.join(', ');
  document.getElementById('seo-titles-input').value = allTitles.join('\n');
}

// -------------------------------------------------------------------------
// Tab 4: AI Đánh Giá Kênh Faceless
// -------------------------------------------------------------------------

async function runStandaloneAIEval() {
  const channelInput = document.getElementById('ai-channel-input')?.value.trim();
  if (!channelInput) {
    showToast('Vui lòng nhập Link kênh đối thủ!', 'warning');
    return;
  }

  showToast('Đang bóc tách dữ liệu kênh trước khi thẩm định AI...', 'info');
  const res = await fetch('/api/spy/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ channel_input: channelInput, max_videos: 20 }),
  });
  const data = await res.json();
  if (!data.success) {
    showToast(data.error, 'error');
    return;
  }
  executeAIEvaluation(data.report);
}

async function executeAIEvaluation(reportData) {
  const resultBox = document.getElementById('ai-eval-result-box');
  const loader = document.getElementById('ai-eval-loader');
  if (resultBox) resultBox.classList.add('hidden');
  if (loader) loader.classList.remove('hidden');

  try {
    const res = await fetch('/api/ai/evaluate-channel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report_data: reportData }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    renderAIEvalResult(data.evaluation);
    showToast('AI đã hoàn tất thẩm định kênh!', 'success');

  } catch (err) {
    showToast(`Lỗi thẩm định AI: ${err.message}`, 'error');
  } finally {
    if (loader) loader.classList.add('hidden');
  }
}

function renderAIEvalResult(ev) {
  const resultBox = document.getElementById('ai-eval-result-box');
  if (!resultBox) return;

  resultBox.classList.remove('hidden');

  const isDangSpy = ev.verdict === 'ĐÁNG SPY';
  const verdictBadgeColor = isDangSpy 
    ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40 shadow-emerald-500/10' 
    : 'bg-rose-500/20 text-rose-300 border-rose-500/40 shadow-rose-500/10';

  resultBox.innerHTML = `
    <!-- Verdict Banner -->
    <div class="glass-card rounded-2xl p-6 mb-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 border ${isDangSpy ? 'border-emerald-500/40' : 'border-rose-500/40'}">
      <div>
        <span class="text-xs text-slate-400 block mb-1">KẾT LUẬN CHIẾN LƯỢC</span>
        <div class="flex items-center gap-3">
          <span class="text-3xl font-extrabold ${verdictBadgeColor} px-4 py-1.5 rounded-xl border shadow-lg">
            ${isDangSpy ? '🚀' : '⚠️'} ${ev.verdict}
          </span>
          <span class="text-sm text-slate-300">Model: <code>${ev.provider_used.toUpperCase()} (${ev.model_used})</code></span>
        </div>
      </div>
      <div class="flex gap-2">
        <button onclick='exportEvaluationFile("md")' class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs transition-colors">
          Tải Báo Cáo .MD 📥
        </button>
        <button onclick='exportEvaluationFile("txt")' class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs transition-colors">
          Tải File .TXT 📄
        </button>
      </div>
    </div>

    <!-- 2 Column Key Metrics -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
      <div class="glass-card rounded-2xl p-5 border border-slate-800">
        <div class="flex items-center justify-between mb-3">
          <h4 class="font-bold text-slate-100 flex items-center gap-2">
            🩺 Sức Khỏe Kênh: <span class="text-emerald-400 font-mono">${ev.health_score}/10</span>
          </h4>
          <span class="px-2.5 py-0.5 rounded-full text-xs ${ev.is_healthy ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}">
            ${ev.is_healthy ? 'Sống Khỏe' : 'Yếu / Tụt Dốc'}
          </span>
        </div>
        <p class="text-xs text-slate-300 leading-relaxed">${ev.health_analysis || 'Chưa có phân tích.'}</p>
      </div>

      <div class="glass-card rounded-2xl p-5 border border-slate-800">
        <div class="flex items-center justify-between mb-3">
          <h4 class="font-bold text-slate-100 flex items-center gap-2">
            🎭 Khả Năng Làm Faceless/AI: <span class="text-purple-400 font-mono">${ev.faceless_score}/10</span>
          </h4>
          <span class="px-2.5 py-0.5 rounded-full text-xs bg-purple-500/20 text-purple-300">
            ${ev.faceless_feasibility}
          </span>
        </div>
        <p class="text-xs text-slate-300 leading-relaxed mb-3">${ev.faceless_analysis || 'Chưa có phân tích.'}</p>
        <div class="flex flex-wrap gap-1.5">
          <span class="text-xs text-slate-400 mr-1">Tool Gợi Ý:</span>
          ${(ev.recommended_tools || []).map(t => `<span class="px-2 py-0.5 rounded-md bg-purple-950/60 border border-purple-500/30 text-[11px] font-mono text-purple-200">${t}</span>`).join('')}
        </div>
      </div>
    </div>

    <!-- Advice & Breakout Format -->
    <div class="glass-card rounded-2xl p-5 border border-slate-800 mb-6">
      <h4 class="font-bold text-slate-100 mb-2 flex items-center gap-2">
        🎯 Lời Khuyên Hành Động & Format Đột Phá
      </h4>
      <p class="text-xs text-blue-300 font-semibold mb-2">Dạng nội dung: ${ev.breakout_formats || 'Đang cập nhật'}</p>
      <p class="text-xs text-slate-300 leading-relaxed">${ev.actionable_advice || 'Không có lời khuyên.'}</p>
    </div>

    <!-- Full Markdown Report -->
    <div class="glass-card rounded-2xl p-6 border border-slate-800">
      <div class="flex items-center justify-between mb-4 pb-3 border-b border-slate-800">
        <h4 class="font-bold text-slate-100">Toàn Văn Báo Cáo Thẩm Định (Markdown)</h4>
        <button onclick="copyToClipboard(document.getElementById('ai-full-report-text').innerText)" class="px-3 py-1 rounded-lg bg-blue-600/20 text-blue-300 hover:bg-blue-600 hover:text-white text-xs transition-colors">
          Sao Chép Tất Cả 📋
        </button>
      </div>
      <div id="ai-full-report-text" class="prose prose-invert max-w-none text-xs text-slate-300 leading-relaxed font-sans whitespace-pre-wrap bg-slate-900/60 p-4 rounded-xl border border-slate-800">
${ev.full_markdown_report}
      </div>
    </div>
  `;
}

// -------------------------------------------------------------------------
// Tab 5: Tối Ưu SEO 3 Tầng (SEO Cleaner)
// -------------------------------------------------------------------------

async function runSEOCleaner() {
  const topic = document.getElementById('seo-topic-input')?.value.trim() || 'YouTube Niche';
  const tagsStr = document.getElementById('seo-tags-input')?.value.trim() || '';
  const titlesStr = document.getElementById('seo-titles-input')?.value.trim() || '';

  const rawTags = tagsStr.split(/[,;\n]/).map(t => t.trim()).filter(Boolean);
  const titles = titlesStr.split('\n').map(t => t.trim()).filter(Boolean);

  if (rawTags.length === 0 && titles.length === 0) {
    showToast('Vui lòng nhập ít nhất thẻ tags hoặc tiêu đề mẫu!', 'warning');
    return;
  }

  const btn = document.getElementById('seo-btn-optimize');
  if (btn) btn.disabled = true;

  try {
    const res = await fetch('/api/seo/optimize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        niche_topic: topic,
        raw_tags: rawTags,
        video_titles: titles,
      }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    renderSEOResult(data.seo);
    showToast('Đã dọn rác và tối ưu 3 tầng SEO thành công!', 'success');

  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderSEOResult(seo) {
  const box = document.getElementById('seo-results-box');
  if (!box) return;

  box.classList.remove('hidden');

  // Mục 1: Channel Keywords
  document.getElementById('seo-kw-count').textContent = `(${seo.channel_keywords.length} từ)`;
  document.getElementById('seo-kw-csv').value = seo.channel_keywords_csv;

  // Mục 2: Default Tags
  document.getElementById('seo-tags-count').textContent = `(${seo.default_tags.length} thẻ)`;
  document.getElementById('seo-tags-csv').value = seo.default_tags_csv;

  // Mục 3: Trend Hooks
  document.getElementById('seo-hooks-count').textContent = `(${seo.trend_hooks.length} cụm từ)`;
  document.getElementById('seo-hooks-csv').value = seo.trend_hooks_csv;
}

// -------------------------------------------------------------------------
// Tab 6: Audio Trending
// -------------------------------------------------------------------------

async function loadAudioTrends() {
  const niche = document.getElementById('audio-preset-select')?.value || 'tiktok';
  const region = document.getElementById('audio-region-select')?.value || 'VN';
  const customQuery = document.getElementById('audio-custom-query')?.value.trim() || '';
  const container = document.getElementById('audio-results-list');
  if (!container) return;

  container.innerHTML = `
    <div class="py-16 text-center text-slate-400">
      <div class="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
      <p>Đang quét 20 âm thanh hot trend...</p>
    </div>
  `;

  try {
    let url = `/api/audio/trending?niche=${niche}&region=${region}&limit=20`;
    if (customQuery) url += `&query=${encodeURIComponent(customQuery)}`;

    const res = await fetch(url);
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    if (data.audio_items.length === 0) {
      container.innerHTML = `<div class="py-12 text-center text-slate-400">Không tìm thấy âm thanh nào.</div>`;
      return;
    }

    container.innerHTML = data.audio_items.map((item, idx) => `
      <div class="glass-card rounded-xl p-4 flex items-center justify-between gap-4 hover:border-blue-500/30 transition-all">
        <div class="flex items-center gap-4 min-w-0">
          <span class="font-mono text-sm font-bold text-slate-500 w-6 text-center">${idx + 1}</span>
          <img src="${item.thumbnail_url || 'https://via.placeholder.com/60'}" class="w-14 h-14 rounded-lg object-cover bg-slate-800 shrink-0">
          <div class="min-w-0">
            <h4 class="font-semibold text-slate-100 text-sm truncate" title="${item.title}">${item.title}</h4>
            <p class="text-xs text-slate-400 truncate mt-0.5">${item.artist}</p>
            <div class="flex items-center gap-2 mt-1.5">
              <span class="px-2 py-0.5 rounded text-[11px] font-bold bg-blue-500/10 text-blue-400 border border-blue-500/20">
                ${item.popularity_tag}
              </span>
              <span class="text-xs font-mono text-slate-400">⏱ ${formatDuration(item.duration_seconds)}</span>
            </div>
          </div>
        </div>
        <div class="flex items-center gap-4 shrink-0">
          <div class="text-right hidden sm:block">
            <span class="text-sm font-bold font-mono text-emerald-400 block">${formatNumber(item.view_count)}</span>
            <span class="text-[11px] text-slate-500">lượt nghe</span>
          </div>
          <a href="${item.url}" target="_blank" class="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium flex items-center gap-1.5 transition-colors">
            Nghe 🎧
          </a>
        </div>
      </div>
    `).join('');

  } catch (err) {
    container.innerHTML = `<div class="py-12 text-center text-rose-400">Lỗi: ${err.message}</div>`;
  }
}

// -------------------------------------------------------------------------
// Tab 7: Check Bật Kiếm Tiền (BKT)
// -------------------------------------------------------------------------

async function checkBKTStatus() {
  const input = document.getElementById('bkt-input-target')?.value.trim();
  const resBox = document.getElementById('bkt-result-box');
  const btn = document.getElementById('bkt-btn-check');

  if (!input) {
    showToast('Vui lòng nhập Link Video hoặc Link Kênh YouTube!', 'warning');
    return;
  }

  if (btn) btn.disabled = true;
  if (resBox) {
    resBox.classList.remove('hidden');
    resBox.innerHTML = `
      <div class="py-12 text-center text-slate-400">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
        <p>Đang quét mã nguồn ytInitialPlayerResponse và cờ kiếm tiền YPP...</p>
      </div>
    `;
  }

  try {
    const res = await fetch('/api/bkt/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target: input }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    renderBKTResult(data.result);

  } catch (err) {
    showToast(err.message, 'error');
    if (resBox) resBox.innerHTML = `<div class="p-6 text-center text-rose-400">Lỗi: ${err.message}</div>`;
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderBKTResult(res) {
  const box = document.getElementById('bkt-result-box');
  if (!box) return;

  const isBKT = res.is_monetized;
  const statusColor = isBKT ? 'text-emerald-400 border-emerald-500/40 bg-emerald-500/10' : 'text-rose-400 border-rose-500/40 bg-rose-500/10';

  box.innerHTML = `
    <div class="glass-card rounded-2xl p-6 border ${isBKT ? 'border-emerald-500/30' : 'border-rose-500/30'}">
      <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-5 border-b border-slate-800">
        <div>
          <span class="text-xs text-slate-400 block mb-1">KẾT QUẢ KIỂM TRA BẬT KIẾM TIỀN</span>
          <div class="flex items-center gap-3">
            <span class="text-2xl font-bold px-4 py-1.5 rounded-xl border ${statusColor}">
              ${isBKT ? '💰' : '🚫'} ${res.status_text}
            </span>
            <span class="text-xs text-slate-400">Độ tin cậy: <b class="text-slate-200">${(res.confidence_score * 100).toFixed(0)}%</b></span>
          </div>
        </div>
        <div class="text-right text-xs text-slate-400">
          <span>Thời gian: ${res.checked_at}</span>
        </div>
      </div>

      <!-- Signals verified -->
      <div class="pt-5">
        <h4 class="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">Bằng Chứng Xác Thực:</h4>
        <ul class="space-y-2">
          ${res.evidence_signals.map(s => `
            <li class="flex items-center gap-2 text-xs text-slate-200 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
              <span>${s}</span>
            </li>
          `).join('')}
        </ul>
      </div>
    </div>
  `;
}

// -------------------------------------------------------------------------
// Tab 8: Kiểm Duyệt Chính Sách (Policy Guard)
// -------------------------------------------------------------------------

async function checkPolicy() {
  const newTitle = document.getElementById('policy-new-title')?.value.trim();
  const historyStr = document.getElementById('policy-history-input')?.value.trim();
  const resBox = document.getElementById('policy-result-box');
  const btn = document.getElementById('policy-btn-check');

  if (!newTitle) {
    showToast('Vui lòng nhập tiêu đề video dự kiến!', 'warning');
    return;
  }

  const pastTitles = historyStr ? historyStr.split('\n').map(t => t.trim()).filter(Boolean) : [];

  if (btn) btn.disabled = true;
  if (resBox) {
    resBox.classList.remove('hidden');
    resBox.innerHTML = `
      <div class="py-12 text-center text-slate-400">
        <div class="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
        <p>AI đang đối soát tiêu đề với luật Misleading Metadata và tệp khán giả...</p>
      </div>
    `;
  }

  try {
    const res = await fetch('/api/policy/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        new_title: newTitle,
        channel_history: pastTitles,
      }),
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    renderPolicyResult(data.result);

  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderPolicyResult(p) {
  const box = document.getElementById('policy-result-box');
  if (!box) return;

  const isSafe = p.is_safe;
  const levelColor = p.risk_level === 'AN TOÀN' 
    ? 'text-emerald-400 border-emerald-500/40 bg-emerald-500/10'
    : (p.risk_level === 'CẢNH BÁO' ? 'text-amber-400 border-amber-500/40 bg-amber-500/10' : 'text-rose-400 border-rose-500/40 bg-rose-500/10');

  box.innerHTML = `
    <div class="glass-card rounded-2xl p-6 border border-slate-800">
      <div class="flex items-center justify-between pb-5 border-b border-slate-800 mb-5">
        <div>
          <span class="text-xs text-slate-400 block mb-1">MỨC ĐỘ RỦI RO CHÍNH SÁCH</span>
          <div class="flex items-center gap-3">
            <span class="text-xl font-bold px-3.5 py-1 rounded-xl border ${levelColor}">
              ${p.risk_level} (${p.risk_score}/100)
            </span>
            <span class="text-xs text-slate-300">Misleading Metadata: <b>${p.misleading_metadata_risk}</b></span>
            <span class="text-xs text-slate-300">Phù hợp khán giả: <b>${p.audience_alignment_status}</b></span>
          </div>
        </div>
      </div>

      <!-- Issues -->
      <div class="mb-5">
        <h4 class="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Vấn đề cần lưu ý:</h4>
        <ul class="space-y-1.5">
          ${p.policy_issues_found.map(iss => `<li class="text-xs text-slate-300 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">• ${iss}</li>`).join('')}
        </ul>
      </div>

      <!-- Recommendations -->
      <div>
        <h4 class="text-xs font-semibold text-emerald-400 uppercase tracking-wider mb-2">Gợi ý tiêu đề thay thế (An toàn 100% & Giữ CTR cao):</h4>
        <div class="space-y-2">
          ${p.safe_title_recommendations.map(t => `
            <div class="flex items-center justify-between p-3 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-emerald-500/30 transition-all">
              <span class="text-xs text-slate-200 font-medium">${t}</span>
              <button onclick="copyToClipboard('${t.replace(/'/g, "\\'")}', 'Đã copy tiêu đề!')" class="px-2.5 py-1 text-xs rounded bg-slate-800 hover:bg-emerald-600 text-slate-300 hover:text-white transition-colors">
                Copy 📋
              </button>
            </div>
          `).join('')}
        </div>
      </div>
    </div>
  `;
}

// -------------------------------------------------------------------------
// Tab 9: Bảng Theo Dõi Đối Thủ (Tracking)
// -------------------------------------------------------------------------

async function loadTrackingChannels() {
  const tbody = document.getElementById('tracking-tbody');
  if (!tbody) return;

  try {
    const res = await fetch('/api/tracking/channels');
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    if (data.channels.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="p-8 text-center text-slate-400">Chưa có kênh nào trong danh sách theo dõi. Bấm "Thêm Kênh" để bắt đầu theo dõi.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.channels.map((c, i) => `
      <tr class="border-b border-slate-800 hover:bg-slate-800/30 transition-colors">
        <td class="p-4 text-center font-mono text-xs text-slate-500">${i + 1}</td>
        <td class="p-4">
          <div class="flex items-center gap-3">
            <img src="${c.avatar_url || 'https://via.placeholder.com/36'}" class="w-9 h-9 rounded-full object-cover bg-slate-800" onerror="this.src='https://via.placeholder.com/36'">
            <div>
              <a href="https://www.youtube.com/channel/${c.channel_id}" target="_blank" class="font-semibold text-slate-100 hover:text-blue-400 text-sm">
                ${c.channel_name}
              </a>
              <span class="text-[11px] text-slate-500 font-mono block">${c.niche_tag || 'Chưa gắn tag'}</span>
            </div>
          </div>
        </td>
        <td class="p-4 text-right font-mono font-medium">${formatNumber(c.current_subscribers)}</td>
        <td class="p-4 text-right font-mono text-xs text-slate-300">${formatNumber(c.current_views)}</td>
        <td class="p-4 text-right font-mono font-bold ${c.delta_sub_today > 0 ? 'text-emerald-400' : (c.delta_sub_today < 0 ? 'text-rose-400' : 'text-slate-400')}">
          ${c.delta_sub_today > 0 ? '+' : ''}${formatNumber(c.delta_sub_today)}
        </td>
        <td class="p-4 text-right font-mono text-xs ${c.delta_view_today > 0 ? 'text-emerald-400' : 'text-slate-400'}">
          ${c.delta_view_today > 0 ? '+' : ''}${formatNumber(c.delta_view_today)}
        </td>
        <td class="p-4 text-center">
          <span class="px-2.5 py-1 rounded-full text-xs font-semibold" style="background: ${c.status_color}22; color: ${c.status_color}; border: 1px solid ${c.status_color}44;">
            ${c.growth_status}
          </span>
        </td>
        <td class="p-4 text-center">
          <button onclick="removeTrackedChannel('${c.channel_id}')" class="px-2 py-1 rounded bg-slate-800 hover:bg-rose-600/40 text-slate-400 hover:text-rose-300 text-xs transition-colors">
            Xóa 🗑️
          </button>
        </td>
      </tr>
    `).join('');

  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" class="p-8 text-center text-rose-400">Lỗi: ${err.message}</td></tr>`;
  }
}

async function quickTrackChannel(channelId, channelName) {
  try {
    const res = await fetch('/api/tracking/channels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel_input: channelId }),
    });
    const data = await res.json();
    if (data.success) {
      showToast(`Đã thêm "${channelName}" vào danh sách theo dõi!`, 'success');
    } else {
      showToast(data.error, 'error');
    }
  } catch (err) {
    showToast('Lỗi thêm kênh theo dõi', 'error');
  }
}

async function addChannelModalSubmit() {
  const input = document.getElementById('tracking-modal-input')?.value.trim();
  const niche = document.getElementById('tracking-modal-niche')?.value.trim();
  const notes = document.getElementById('tracking-modal-notes')?.value.trim();

  if (!input) {
    showToast('Vui lòng nhập Link hoặc ID kênh!', 'warning');
    return;
  }

  try {
    const res = await fetch('/api/tracking/channels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel_input: input, niche_tag: niche, notes }),
    });
    const data = await res.json();
    if (data.success) {
      showToast('Đã thêm kênh thành công!', 'success');
      document.getElementById('tracking-modal')?.classList.add('hidden');
      loadTrackingChannels();
    } else {
      showToast(data.error, 'error');
    }
  } catch (e) {
    showToast(e.message, 'error');
  }
}

async function updateTodayTracking() {
  const btn = document.getElementById('tracking-btn-update-today');
  if (btn) btn.disabled = true;
  showToast('Đang cập nhật số liệu và tính toán ΔSub, ΔView hôm nay...', 'info');

  try {
    const res = await fetch('/api/tracking/update-today', { method: 'POST' });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    showToast(`Cập nhật thành công ${data.summary.updated} kênh!`, 'success');
    loadTrackingChannels();
  } catch (err) {
    showToast(`Lỗi: ${err.message}`, 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function removeTrackedChannel(channelId) {
  if (!confirm('Bạn có chắc muốn xóa kênh này khỏi danh sách theo dõi?')) return;
  await fetch(`/api/tracking/channels/${channelId}`, { method: 'DELETE' });
  showToast('Đã xóa kênh!', 'info');
  loadTrackingChannels();
}

// -------------------------------------------------------------------------
// Tab 10: Cài Đặt API & Cấu Hình (Settings)
// -------------------------------------------------------------------------

async function loadSettings() {
  try {
    const res = await fetch('/api/config');
    const data = await res.json();
    if (!data.success) return;

    const cfg = data.config;
    state.config = cfg;

    // YouTube API Keys
    document.getElementById('settings-yt-keys').value = (cfg.youtube_api_keys_raw || []).join('\n');

    // AI Active Provider
    document.getElementById('settings-ai-provider').value = cfg.active_ai_provider || 'gemini';
    onAIProviderChanged();

  } catch (e) {
    console.error(e);
  }
}

function onAIProviderChanged() {
  const prov = document.getElementById('settings-ai-provider')?.value || 'gemini';
  const customBox = document.getElementById('settings-custom-url-box');
  if (customBox) {
    if (prov === 'custom') {
      customBox.classList.remove('hidden');
    } else {
      customBox.classList.add('hidden');
    }
  }

  // Load provider values
  if (state.config && state.config.ai_providers) {
    const pCfg = state.config.ai_providers[prov] || {};
    document.getElementById('settings-ai-key').value = pCfg.api_key || '';
    document.getElementById('settings-ai-model').value = pCfg.model || '';
    if (prov === 'custom') {
      document.getElementById('settings-ai-base-url').value = pCfg.base_url || '';
    }
  }
}

async function testAIConnection() {
  const prov = document.getElementById('settings-ai-provider')?.value || 'gemini';
  const btn = document.getElementById('settings-btn-test-ai');
  if (btn) btn.disabled = true;

  showToast(`Đang kiểm tra kết nối tới ${prov.toUpperCase()}...`, 'info');

  try {
    const res = await fetch('/api/config/test-ai', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider: prov }),
    });
    const data = await res.json();
    if (data.success) {
      showToast(data.message, 'success');
    } else {
      showToast(data.message, 'error');
    }
  } catch (e) {
    showToast(e.message, 'error');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function saveSettings() {
  const ytKeysStr = document.getElementById('settings-yt-keys')?.value || '';
  const ytKeys = ytKeysStr.split('\n').map(k => k.trim()).filter(Boolean);

  const prov = document.getElementById('settings-ai-provider')?.value || 'gemini';
  const apiKey = document.getElementById('settings-ai-key')?.value.trim();
  const model = document.getElementById('settings-ai-model')?.value.trim();
  const baseUrl = document.getElementById('settings-ai-base-url')?.value.trim();

  const payload = {
    active_ai_provider: prov,
    youtube_api_keys: ytKeys,
    ai_providers: {
      [prov]: {
        api_key: apiKey,
        model: model,
        base_url: baseUrl,
      }
    }
  };

  try {
    const res = await fetch('/api/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.success) {
      showToast('Đã lưu cấu hình an toàn vào config.json!', 'success');
      loadSettings();
    } else {
      showToast('Lỗi lưu cài đặt', 'error');
    }
  } catch (e) {
    showToast(e.message, 'error');
  }
}

// -------------------------------------------------------------------------
// App Bootstrap
// -------------------------------------------------------------------------

document.addEventListener('DOMContentLoaded', () => {
  // Bind Nav Tabs
  document.querySelectorAll('.nav-tab').forEach(btn => {
    btn.addEventListener('click', () => {
      const tabId = btn.getAttribute('data-tab');
      if (tabId) switchTab(tabId);
    });
  });

  // Load initial tab
  switchTab('tab-home');
});
