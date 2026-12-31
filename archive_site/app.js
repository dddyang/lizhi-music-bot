(() => {
  const DATA = window.ARCHIVE_DATA || { channel: "libimusic", bot: "libi_music_bot", stats: {}, albums: [], songs: [], videos: [] };
  const CHANNEL = DATA.channel || "libimusic";
  const tgSongLink = (s) => s.mid ? `https://t.me/${CHANNEL}/${s.mid}` : `https://t.me/${CHANNEL}`;

  const CAT_LABELS = {
    studio: "录音室专辑",
    live: "官方现场",
    japan: "日本唱片",
    bootleg: "民间现场/合辑",
    other: "其他",
  };

  const escapeHtml = (str) => String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

  const highlight = (text, q) => {
    const safe = escapeHtml(text);
    if (!q) return safe;
    const esc = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return safe.replace(new RegExp(`(${esc})`, "gi"), "<mark>$1</mark>");
  };

  const fmtDuration = (sec) => {
    sec = Number(sec || 0);
    if (!sec) return "";
    const m = Math.floor(sec / 60);
    const s = String(sec % 60).padStart(2, "0");
    return `${m}:${s}`;
  };

  // 构建同歌多版本索引
  const versionMap = new Map();
  DATA.songs.forEach((s) => {
    const key = (s.nt || s.t || "").trim().toLowerCase();
    if (!key) return;
    if (!versionMap.has(key)) versionMap.set(key, []);
    versionMap.get(key).push(s);
  });

  // --- Tab 切换 ---
  const tabBtns = document.querySelectorAll(".tab-btn");
  const views = document.querySelectorAll(".view");
  function switchTab(tab) {
    tabBtns.forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
    views.forEach((v) => v.classList.toggle("active", v.id === `view-${tab}`));
    if (tab === "card") renderCard();
  }
  tabBtns.forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));

  // --- 日夜模式 ---
  const themeToggle = document.getElementById("themeToggle");
  if (localStorage.getItem("lz_theme") === "dark") {
    document.body.classList.add("dark");
    themeToggle.textContent = "☀️";
  }
  themeToggle.addEventListener("click", () => {
    const dark = document.body.classList.toggle("dark");
    themeToggle.textContent = dark ? "☀️" : "🌙";
    localStorage.setItem("lz_theme", dark ? "dark" : "light");
  });

  // --- 统计条 ---
  const st = DATA.stats || {};
  document.getElementById("statsStrip").innerHTML = [
    ["唱片总数", st.albums || DATA.albums.length],
    ["收录音频", st.songs || DATA.songs.length],
    ["歌词档案", st.lyrics || 0],
    ["影像实况", st.videos || DATA.videos.length],
  ].map(([label, num]) => `
    <div class="stat-card">
      <div class="stat-num">${num}</div>
      <div class="stat-label">${label}</div>
    </div>
  `).join("");

  // --- 弹窗 ---
  const backdrop = document.getElementById("modalBackdrop");
  const modalTitle = document.getElementById("modalTitle");
  const modalSub = document.getElementById("modalSub");
  const modalDesc = document.getElementById("modalDesc");
  const modalBody = document.getElementById("modalBody");
  const closeModal = () => backdrop.classList.remove("open");
  document.getElementById("modalClose").addEventListener("click", closeModal);
  backdrop.addEventListener("click", (e) => { if (e.target === backdrop) closeModal(); });

  function renderTrackRow(s, q = "", showAlbum = true) {
    const vCount = (versionMap.get((s.nt || s.t).trim().toLowerCase()) || []).length;
    let snippet = "";
    if (q && s.ly) {
      const idx = s.ly.toLowerCase().indexOf(q.toLowerCase());
      if (idx !== -1) {
        const start = Math.max(0, idx - 18);
        const end = Math.min(s.ly.length, idx + q.length + 34);
        snippet = (start > 0 ? "…" : "") + s.ly.slice(start, end).replace(/\n+/g, " / ") + (end < s.ly.length ? "…" : "");
      }
    }
    const metaParts = [];
    if (showAlbum) metaParts.push(`${s.al}${s.y ? ` (${s.y})` : ""}`);
    const dur = fmtDuration(s.d);
    if (dur) metaParts.push(dur);

    return `
      <div class="track-row">
        <div class="track-main">
          <div class="track-title">${highlight(s.t, q)}</div>
          <div class="track-sub">${escapeHtml(metaParts.join(" · "))}</div>
          ${snippet ? `<div class="track-lyric">${highlight(snippet, q)}</div>` : ""}
        </div>
        <div class="track-actions">
          ${vCount > 1 ? `<button class="btn btn-sm" data-action="versions" data-key="${escapeHtml((s.nt || s.t).trim().toLowerCase())}">对比 ${vCount} 版</button>` : ""}
          ${s.ly ? `<button class="btn btn-sm" data-action="card" data-id="${s.id}">做卡片</button>` : ""}
          <a class="btn btn-sm btn-primary" href="${tgSongLink(s)}" target="_blank" rel="noopener">去 TG 听</a>
        </div>
      </div>
    `;
  }

  function openAlbumModal(albumName) {
    const album = DATA.albums.find((a) => a.name === albumName);
    const tracks = DATA.songs.filter((s) => s.al === albumName);
    modalTitle.textContent = albumName;
    modalSub.textContent = `${album?.year || "年份未详"} · ${CAT_LABELS[album?.cat] || "专辑"} · 共 ${tracks.length} 首`;
    if (album?.desc) {
      modalDesc.style.display = "block";
      modalDesc.textContent = album.desc;
    } else {
      modalDesc.style.display = "none";
    }
    modalBody.innerHTML = tracks.map((s) => renderTrackRow(s, "", false)).join("");
    backdrop.classList.add("open");
  }

  function openVersionsModal(key) {
    const list = (versionMap.get(key) || []).slice().sort((a, b) => (a.y || 9999) - (b.y || 9999));
    if (!list.length) return;
    modalTitle.textContent = `《${list[0].nt || list[0].t}》多版本对比`;
    modalSub.textContent = `共收录 ${list.length} 个版本，按时间顺序排列`;
    modalDesc.style.display = "none";
    modalBody.innerHTML = list.map((s) => renderTrackRow(s, "", true)).join("");
    backdrop.classList.add("open");
  }

  // 全局委托处理 track-actions
  document.body.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-action]");
    if (!btn) return;
    const action = btn.dataset.action;
    if (action === "versions") {
      openVersionsModal(btn.dataset.key);
    } else if (action === "card") {
      const song = DATA.songs.find((s) => s.id === Number(btn.dataset.id));
      if (song) {
        closeModal();
        loadSongIntoCard(song);
        switchTab("card");
      }
    }
  });

  // --- 唱片网格与分类筛选 ---
  let currentCat = "all";
  const albumGrid = document.getElementById("albumGrid");
  const albumCountText = document.getElementById("albumCountText");

  function renderAlbums() {
    const list = currentCat === "all" ? DATA.albums : DATA.albums.filter((a) => a.cat === currentCat);
    albumCountText.textContent = `当前显示 ${list.length} 张唱片 · 点击展开曲目`;
    albumGrid.innerHTML = list.map((a) => `
      <div class="album-card" data-album="${escapeHtml(a.name)}">
        <div>
          <div class="album-meta">
            <span class="album-year">${a.year || "—"}</span>
            <span>${a.count} 首</span>
          </div>
          <div class="album-title" style="margin-top:6px;">${escapeHtml(a.name)}</div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
          <span class="badge">${CAT_LABELS[a.cat] || "其他"}</span>
          ${a.tag ? `<span class="badge">${escapeHtml(a.tag.replace(/[\[\]]/g, ""))}</span>` : ""}
        </div>
      </div>
    `).join("");
  }

  albumGrid.addEventListener("click", (e) => {
    const card = e.target.closest(".album-card");
    if (card) openAlbumModal(card.dataset.album);
  });

  document.querySelectorAll("#catChips .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#catChips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      currentCat = chip.dataset.cat;
      renderAlbums();
      if (searchInput.value.trim()) runSearch();
    });
  });

  // --- 实时搜索（歌名 / 专辑 / 拼音 / 歌词全文） ---
  const searchInput = document.getElementById("searchInput");
  const clearSearchBtn = document.getElementById("clearSearchBtn");
  const searchResultsWrap = document.getElementById("searchResultsWrap");
  const searchResults = document.getElementById("searchResults");
  const searchResultTitle = document.getElementById("searchResultTitle");
  const searchResultCount = document.getElementById("searchResultCount");
  const albumSection = document.getElementById("albumSection");

  function runSearch() {
    const q = searchInput.value.trim();
    clearSearchBtn.style.display = q ? "inline-flex" : "none";
    if (!q) {
      searchResultsWrap.style.display = "none";
      albumSection.style.display = "block";
      return;
    }
    const ql = q.toLowerCase();
    const hits = DATA.songs.filter((s) => {
      if (currentCat !== "all" && s.cat !== currentCat) return false;
      return (s.t && s.t.toLowerCase().includes(ql))
        || (s.al && s.al.toLowerCase().includes(ql))
        || (s.p && s.p.toLowerCase().includes(ql))
        || (s.ly && s.ly.toLowerCase().includes(ql));
    });
    albumSection.style.display = "none";
    searchResultsWrap.style.display = "block";
    searchResultTitle.textContent = `“${q}” 检索结果`;
    searchResultCount.textContent = `共命中 ${hits.length} 首${hits.length > 60 ? "（仅展示前 60 首）" : ""}`;
    if (!hits.length) {
      searchResults.innerHTML = `<div class="empty">没有找到匹配的歌曲或歌词，换个关键词试试？</div>`;
    } else {
      searchResults.innerHTML = hits.slice(0, 60).map((s) => renderTrackRow(s, q, true)).join("");
    }
  }
  searchInput.addEventListener("input", runSearch);
  clearSearchBtn.addEventListener("click", () => { searchInput.value = ""; runSearch(); });

  // 随机抽一首
  document.getElementById("randomSongBtn").addEventListener("click", () => {
    const s = DATA.songs[Math.floor(Math.random() * DATA.songs.length)];
    if (!s) return;
    modalTitle.textContent = `🎲 今日随机：${s.t}`;
    modalSub.textContent = `${s.al}${s.y ? ` · ${s.y}` : ""}`;
    modalDesc.style.display = "none";
    modalBody.innerHTML = renderTrackRow(s, "", true)
      + (s.ly ? `<div style="padding:16px 20px;white-space:pre-line;font-family:var(--font-serif);font-size:15px;line-height:1.9;border-top:1px solid var(--line);">${escapeHtml(s.ly.split("\n").slice(0, 12).join("\n"))}</div>` : "");
    backdrop.classList.add("open");
  });

  renderAlbums();

  // --- 2. 跨年与影像时间轴 ---
  const videoCats = ["全部", ...Array.from(new Set(DATA.videos.map((v) => v.c)))];
  let currentVcat = "历年跨年与演唱会现场";
  if (!videoCats.includes(currentVcat)) currentVcat = "全部";
  const videoChips = document.getElementById("videoChips");
  const videoTimeline = document.getElementById("videoTimeline");
  const videoCountText = document.getElementById("videoCountText");
  const videoSectionTitle = document.getElementById("videoSectionTitle");

  function renderVideoChips() {
    videoChips.innerHTML = videoCats.map((c) => `
      <button class="chip ${c === currentVcat ? "active" : ""}" data-vcat="${escapeHtml(c)}">${escapeHtml(c)}</button>
    `).join("");
  }

  function renderVideos() {
    const list = currentVcat === "全部" ? DATA.videos : DATA.videos.filter((v) => v.c === currentVcat);
    videoSectionTitle.textContent = currentVcat === "全部" ? "全部影像归档" : currentVcat;
    videoCountText.textContent = `共 ${list.length} 部`;
    videoTimeline.innerHTML = list.map((v) => `
      <div class="tl-item">
        <div>
          <div class="tl-year">${v.y ? v.y : "经典档案"} · ${escapeHtml(v.c)}${v.ds ? ` · ${escapeHtml(v.ds)}` : ""}</div>
          <div class="tl-title" style="margin-top:2px;">${escapeHtml(v.t)}</div>
        </div>
        <a class="btn btn-sm btn-primary" href="${escapeHtml(v.lk || `https://t.me/${CHANNEL}`)}" target="_blank" rel="noopener">观看</a>
      </div>
    `).join("");
  }

  videoChips.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    currentVcat = chip.dataset.vcat;
    renderVideoChips();
    renderVideos();
  });
  renderVideoChips();
  renderVideos();

  // --- 3. 歌词金句卡片生成器 ---
  const lyricSongs = DATA.songs.filter((s) => s.ly && s.ly.split("\n").filter(Boolean).length >= 2);
  const cardSongSearch = document.getElementById("cardSongSearch");
  const cardSuggest = document.getElementById("cardSuggest");
  const lyricPickerWrap = document.getElementById("lyricPickerWrap");
  const lyricPicker = document.getElementById("lyricPicker");
  const cardText = document.getElementById("cardText");
  const cardTitleInput = document.getElementById("cardTitleInput");
  const cardMetaInput = document.getElementById("cardMetaInput");
  const canvas = document.getElementById("cardCanvas");
  const ctx = canvas.getContext("2d");

  const CARD_THEMES = {
    paper: { bg: "#f5f0e6", border: "#d8cfc0", ink: "#22201c", muted: "#756d61", accent: "#8f3424" },
    vinyl: { bg: "#1b1a18", border: "#34322e", ink: "#f0ece4", muted: "#9e968a", accent: "#d46b57" },
    moss:  { bg: "#26302a", border: "#3c4b42", ink: "#eaf0ea", muted: "#a5b5a8", accent: "#d7b46a" },
    rain:  { bg: "#dce1e5", border: "#bcc5cc", ink: "#1e262c", muted: "#5d6a75", accent: "#3f5f78" },
  };
  let currentCardTheme = "paper";
  let pickedLines = [];

  function loadSongIntoCard(song, randomSlice = false) {
    cardTitleInput.value = song.t;
    cardMetaInput.value = `${song.al}${song.y ? ` · ${song.y}` : ""}`;
    const lines = (song.ly || "").split("\n").map((l) => l.trim()).filter(Boolean);
    pickedLines = [];
    if (lines.length) {
      let start = 0;
      if (randomSlice && lines.length > 3) {
        start = Math.floor(Math.random() * Math.max(1, lines.length - 3));
      }
      const slice = lines.slice(start, start + Math.min(4, lines.length));
      cardText.value = slice.join("\n");
      pickedLines = slice.map((_, idx) => start + idx);
    }
    lyricPickerWrap.style.display = lines.length ? "block" : "none";
    lyricPicker.innerHTML = lines.map((ln, idx) => `
      <div class="lyric-line-opt ${pickedLines.includes(idx) ? "picked" : ""}" data-idx="${idx}">${escapeHtml(ln)}</div>
    `).join("");
    renderCard();
  }

  lyricPicker.addEventListener("click", (e) => {
    const el = e.target.closest(".lyric-line-opt");
    if (!el) return;
    const idx = Number(el.dataset.idx);
    if (pickedLines.includes(idx)) {
      pickedLines = pickedLines.filter((i) => i !== idx);
      el.classList.remove("picked");
    } else {
      pickedLines.push(idx);
      pickedLines.sort((a, b) => a - b);
      el.classList.add("picked");
    }
    const opts = Array.from(lyricPicker.querySelectorAll(".lyric-line-opt"));
    cardText.value = pickedLines.map((i) => opts[i]?.textContent || "").filter(Boolean).join("\n");
    renderCard();
  });

  cardSongSearch.addEventListener("input", () => {
    const q = cardSongSearch.value.trim().toLowerCase();
    if (!q) { cardSuggest.classList.remove("show"); return; }
    const hits = lyricSongs.filter((s) => s.t.toLowerCase().includes(q) || s.al.toLowerCase().includes(q) || (s.p && s.p.toLowerCase().includes(q))).slice(0, 12);
    if (!hits.length) { cardSuggest.classList.remove("show"); return; }
    cardSuggest.innerHTML = hits.map((s) => `<div class="suggest-item" data-id="${s.id}">${escapeHtml(s.t)} <span class="muted">· ${escapeHtml(s.al)}</span></div>`).join("");
    cardSuggest.classList.add("show");
  });

  cardSuggest.addEventListener("click", (e) => {
    const item = e.target.closest(".suggest-item");
    if (!item) return;
    const song = lyricSongs.find((s) => s.id === Number(item.dataset.id));
    if (song) {
      loadSongIntoCard(song, false);
      cardSongSearch.value = song.t;
      cardSuggest.classList.remove("show");
    }
  });

  document.getElementById("cardRandomBtn").addEventListener("click", () => {
    const s = lyricSongs[Math.floor(Math.random() * lyricSongs.length)];
    if (s) loadSongIntoCard(s, true);
  });

  document.querySelectorAll("#cardThemes .swatch").forEach((sw) => {
    sw.addEventListener("click", () => {
      document.querySelectorAll("#cardThemes .swatch").forEach((x) => x.classList.remove("active"));
      sw.classList.add("active");
      currentCardTheme = sw.dataset.theme;
      renderCard();
    });
  });

  [cardText, cardTitleInput, cardMetaInput].forEach((el) => el.addEventListener("input", renderCard));

  function wrapLines(context, text, maxWidth) {
    const out = [];
    for (const raw of text.split("\n")) {
      if (!raw.trim()) { out.push(""); continue; }
      let line = "";
      for (const ch of raw) {
        const test = line + ch;
        if (context.measureText(test).width > maxWidth && line) {
          out.push(line);
          line = ch;
        } else {
          line = test;
        }
      }
      if (line) out.push(line);
    }
    return out;
  }

  function renderCard() {
    const t = CARD_THEMES[currentCardTheme] || CARD_THEMES.paper;
    const W = canvas.width;
    const H = canvas.height;
    ctx.fillStyle = t.bg;
    ctx.fillRect(0, 0, W, H);

    // 内框线
    ctx.strokeStyle = t.border;
    ctx.lineWidth = 2;
    ctx.strokeRect(48, 48, W - 96, H - 96);

    // 顶部引号与短横线
    ctx.fillStyle = t.accent;
    ctx.font = 'bold 92px Georgia, serif';
    ctx.fillText("“", 96, 195);

    ctx.fillStyle = t.accent;
    ctx.fillRect(102, 232, 64, 4);

    // 歌词正文
    ctx.fillStyle = t.ink;
    ctx.font = '500 46px "Songti SC", "STSong", "Noto Serif SC", Georgia, serif';
    const rawText = (cardText.value || "这个世界会好吗").trim();
    const lines = wrapLines(ctx, rawText, W - 208).slice(0, 12);
    const lineHeight = 76;
    const totalH = lines.length * lineHeight;
    let y = Math.max(330, Math.round((H - 220 - totalH) / 2) + 80);

    lines.forEach((ln) => {
      ctx.fillText(ln, 102, y);
      y += lineHeight;
    });

    // 底部出处
    ctx.strokeStyle = t.border;
    ctx.beginPath();
    ctx.moveTo(102, H - 230);
    ctx.lineTo(W - 102, H - 230);
    ctx.stroke();

    ctx.fillStyle = t.ink;
    ctx.font = '700 34px "Songti SC", "STSong", "Noto Serif SC", Georgia, serif';
    ctx.fillText(`——《${cardTitleInput.value || "无题"}》`, 102, H - 165);

    ctx.fillStyle = t.muted;
    ctx.font = '400 24px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.fillText(cardMetaInput.value || "", 102, H - 118);

    // 右下角极小水印
    ctx.textAlign = "right";
    ctx.fillStyle = t.muted;
    ctx.font = '400 20px -apple-system, "PingFang SC", sans-serif';
    ctx.fillText("@libimusic", W - 102, H - 118);
    ctx.textAlign = "left";
  }

  let lastCardBlob = null;
  let lastCardFilename = "lizhi-card.png";

  function canvasToBlob(cvs) {
    return new Promise((resolve) => cvs.toBlob(resolve, "image/png"));
  }

  async function shareOrDownloadBlob(blob, filename) {
    const file = new File([blob], filename, { type: "image/png" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title: filename });
        return true;
      } catch (err) {
        if (err && err.name === "AbortError") return true;
      }
    }
    return false;
  }

  async function exportCard() {
    renderCard();
    const filename = `lizhi-${(cardTitleInput.value || "lyric").replace(/[\\/:*?"<>|]/g, "_")}.png`;
    lastCardFilename = filename;
    const blob = await canvasToBlob(canvas);
    if (!blob) return;
    lastCardBlob = blob;

    const isMobile = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent);
    if (isMobile) {
      // 优先弹出手机原生分享面板（iOS 可直接点「存储图像」存入相册）
      const shared = await shareOrDownloadBlob(blob, filename);
      if (shared) return;
      // 兜底：使用 blob URL 展示在灯箱中，并提供再次触发或下载
      const blobUrl = URL.createObjectURL(blob);
      if (typeof openLightbox === "function") {
        openLightbox([blobUrl], 0, "请长按图片保存，或截图保存 · 下滑关闭", blobUrl);
      }
      return;
    }

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.download = filename;
    a.href = url;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  document.getElementById("downloadCardBtn").addEventListener("click", exportCard);
  const bottomExportBtn = document.getElementById("downloadCardBtnBottom");
  if (bottomExportBtn) bottomExportBtn.addEventListener("click", exportCard);

  // 默认载入一首经典歌词
  const defaultSong = lyricSongs.find((s) => s.t.includes("梵高先生") && s.cat === "studio") || lyricSongs[0];
  if (defaultSong) loadSongIntoCard(defaultSong, false);

  // --- 4. 乐迷记忆测验 ---
  const quizBox = document.getElementById("quizBox");
  let quizQuestions = [];
  let qIdx = 0;
  let score = 0;

  const shuffle = (arr) => arr.slice().sort(() => Math.random() - 0.5);

  function buildQuiz() {
    const studioSongs = DATA.songs.filter((s) => s.cat === "studio");
    const uniqueByTitle = [];
    const seen = new Set();
    for (const s of shuffle(lyricSongs)) {
      const k = (s.nt || s.t).toLowerCase();
      if (seen.has(k) || s.t.length > 18) continue;
      seen.add(k);
      uniqueByTitle.push(s);
    }

    const qs = [];
    // 6 道看歌词猜歌名
    for (const s of uniqueByTitle.slice(0, 6)) {
      const lines = s.ly.split("\n").map((l) => l.trim()).filter((l) => l.length >= 6 && !l.includes(s.nt || s.t));
      if (lines.length < 2) continue;
      const start = Math.floor(Math.random() * Math.max(1, lines.length - 2));
      const prompt = lines.slice(start, start + 2).join("\n");
      const distractors = shuffle(uniqueByTitle.filter((x) => x.nt !== s.nt)).slice(0, 3).map((x) => x.nt || x.t);
      const ans = s.nt || s.t;
      qs.push({
        type: "看歌词猜歌名",
        prompt,
        options: shuffle([ans, ...distractors]),
        answer: ans,
        explain: `出自《${s.al}》${s.y ? `（${s.y}）` : ""}`,
      });
    }

    // 4 道录音室专辑/年份题
    const albums = Array.from(new Set(studioSongs.map((s) => s.al)));
    const years = Array.from(new Set(studioSongs.map((s) => s.y).filter(Boolean))).sort();
    for (const s of shuffle(studioSongs).slice(0, 4)) {
      if (Math.random() > 0.5 && years.length >= 4) {
        const ans = String(s.y);
        const distractors = shuffle(years.filter((y) => String(y) !== ans)).slice(0, 3).map(String);
        qs.push({
          type: "猜发行年份",
          prompt: `录音室专辑《${s.al}》\n（收录《${s.t}》）发行于哪一年？`,
          options: shuffle([ans, ...distractors]),
          answer: ans,
          explain: `《${s.al}》发行于 ${s.y} 年`,
        });
      } else {
        const ans = s.al;
        const distractors = shuffle(albums.filter((a) => a !== ans)).slice(0, 3);
        qs.push({
          type: "猜所属专辑",
          prompt: `歌曲《${s.t}》\n最早收录于哪张录音室专辑？`,
          options: shuffle([ans, ...distractors]),
          answer: ans,
          explain: `收录于 ${s.y} 年《${s.al}》`,
        });
      }
    }

    quizQuestions = shuffle(qs).slice(0, 10);
    qIdx = 0;
    score = 0;
    renderQuizStart();
  }

  function renderQuizStart() {
    quizBox.innerHTML = `
      <div style="text-align:center;padding:18px 8px;">
        <div style="font-size:44px;margin-bottom:8px;">🎸</div>
        <h2 style="font-family:var(--font-serif);margin:0 0 8px;">准备好接受南京老乐迷考验了吗？</h2>
        <p class="muted" style="margin:0 0 22px;">共 10 道随机题目 · 全部从曲库动态生成 · 无后端无记录</p>
        <button class="btn btn-primary" id="startQuizBtn" style="padding:10px 26px;font-size:15px;">开始答题</button>
      </div>
    `;
    document.getElementById("startQuizBtn").addEventListener("click", renderQuizQuestion);
  }

  function renderQuizQuestion() {
    const q = quizQuestions[qIdx];
    const pct = Math.round((qIdx / quizQuestions.length) * 100);
    quizBox.innerHTML = `
      <div class="quiz-progress">
        <span>第 ${qIdx + 1} / ${quizQuestions.length} 题 · ${q.type}</span>
        <span>得分：${score}</span>
      </div>
      <div class="progress-bar"><div style="width:${pct}%"></div></div>
      <div class="quiz-prompt">${escapeHtml(q.prompt)}</div>
      <div class="quiz-options">
        ${q.options.map((opt) => `<button class="opt-btn" data-opt="${escapeHtml(opt)}">${escapeHtml(opt)}</button>`).join("")}
      </div>
      <div class="quiz-feedback" id="quizFeedback"></div>
      <div style="display:flex;justify-content:flex-end;margin-top:10px;">
        <button class="btn btn-primary" id="nextQBtn" style="display:none;">${qIdx + 1 < quizQuestions.length ? "下一题" : "查看称号"}</button>
      </div>
    `;

    const opts = quizBox.querySelectorAll(".opt-btn");
    const fb = document.getElementById("quizFeedback");
    const nextBtn = document.getElementById("nextQBtn");

    opts.forEach((btn) => {
      btn.addEventListener("click", () => {
        const picked = btn.dataset.opt;
        const ok = picked === q.answer;
        if (ok) score++;
        opts.forEach((b) => {
          b.disabled = true;
          if (b.dataset.opt === q.answer) b.classList.add("correct");
          else if (b === btn) b.classList.add("wrong");
        });
        fb.textContent = (ok ? "✅ 答对了！" : `❌ 正确答案：${q.answer}。`) + " " + q.explain;
        nextBtn.style.display = "inline-flex";
      });
    });

    nextBtn.addEventListener("click", () => {
      qIdx++;
      if (qIdx < quizQuestions.length) renderQuizQuestion();
      else renderQuizResult();
    });
  }

  function renderQuizResult() {
    let title = "初识南京";
    let desc = "不妨去档案馆里翻翻早期录音室专辑，每一首都值得细听。";
    if (score >= 9) {
      title = "南京老乐迷 · 满级档案员";
      desc = "跨年第一排常客，每句歌词和年份都刻在 DNA 里了。";
    } else if (score >= 7) {
      title = "叁叁肆同行者";
      desc = "相当熟悉！大部分经典旋律与专辑脉络都难不倒你。";
    } else if (score >= 5) {
      title = "跨年云观众";
      desc = "稳扎稳打，再去听两遍《I/O》或《梵高先生》就能轻松上分。";
    }

    quizBox.innerHTML = `
      <div style="text-align:center;padding:18px 8px;">
        <div class="muted">你的乐迷段位</div>
        <div style="font-size:48px;font-weight:700;color:var(--accent);margin:6px 0;">${score} / ${quizQuestions.length}</div>
        <h2 style="font-family:var(--font-serif);margin:0 0 8px;">${title}</h2>
        <p class="muted" style="margin:0 0 22px;">${desc}</p>
        <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;">
          <button class="btn btn-primary" id="retryQuizBtn">再测一轮</button>
          <a class="btn" href="https://t.me/${CHANNEL}" target="_blank" rel="noopener">去 @${CHANNEL} 听歌</a>
        </div>
      </div>
    `;
    document.getElementById("retryQuizBtn").addEventListener("click", buildQuiz);
  }

  buildQuiz();

  // --- 5. 最新动态（读取 updates.json） ---
  const updatesMeta = document.getElementById("updatesMeta");
  const updatesList = document.getElementById("updatesList");
  const jikeProfileBtn = document.getElementById("jikeProfileBtn");

  function fmtBeijingTime(str) {
    if (!str) return "最新";
    if (/^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}/.test(str)) return str.slice(0, 16);
    const d = new Date(str);
    if (Number.isNaN(d.getTime())) return str;
    const bj = new Date(d.getTime() + 8 * 3600 * 1000);
    const p = (n) => String(n).padStart(2, "0");
    return `${bj.getUTCFullYear()}-${p(bj.getUTCMonth() + 1)}-${p(bj.getUTCDate())} ${p(bj.getUTCHours())}:${p(bj.getUTCMinutes())}`;
  }

  const UPDATES_PER_PAGE = 10;
  let updatesAllItems = [];
  let updatesPage = 1;
  let updatesSyncedAt = "";

  function renderUpdatesPage(scrollTop = false) {
    if (!updatesList) return;
    const total = updatesAllItems.length;
    if (!total) {
      updatesMeta.textContent = updatesSyncedAt ? `上次同步：${updatesSyncedAt} · 共 0 条` : "共 0 条";
      updatesList.innerHTML = `<div class="empty">暂无已同步动态。<br/>配置可用的 RSSHub 源（GitHub Secret: <code>JIKE_RSS_URL</code>）后，定时任务会自动更新此处；也可先点击右上角前往即刻主页查看。</div>`;
      return;
    }
    const totalPages = Math.max(1, Math.ceil(total / UPDATES_PER_PAGE));
    updatesPage = Math.min(Math.max(1, updatesPage), totalPages);
    const start = (updatesPage - 1) * UPDATES_PER_PAGE;
    const pageItems = updatesAllItems.slice(start, start + UPDATES_PER_PAGE);

    updatesMeta.textContent = `${updatesSyncedAt ? `上次同步：${updatesSyncedAt} · ` : ""}第 ${updatesPage}/${totalPages} 页 · 共 ${total} 条`;
    const cardsHtml = pageItems.map((it, itemIdx) => `
      <article class="update-card">
        <div class="update-head">
          <span>${escapeHtml(fmtBeijingTime(it.date))}</span>
          ${it.link ? `<a href="${escapeHtml(it.link)}" target="_blank" rel="noopener" style="color:var(--accent);">查看原文 ↗</a>` : ""}
        </div>
        <div class="update-text">${escapeHtml(it.text || "")}</div>
        ${Array.isArray(it.images) && it.images.length ? `<div class="update-imgs">${it.images.slice(0, 9).map((src, imgIdx) => `<img src="${escapeHtml(src)}" alt="动态配图" loading="lazy" data-lb-item="${itemIdx}" data-lb-idx="${imgIdx}" />`).join("")}</div>` : ""}
      </article>
    `).join("");

    const pagerHtml = totalPages > 1 ? `
      <div class="pager" aria-label="动态分页">
        <button class="btn btn-sm" data-pg="1" ${updatesPage <= 1 ? "disabled" : ""}>首页</button>
        <button class="btn btn-sm" data-pg="${updatesPage - 1}" ${updatesPage <= 1 ? "disabled" : ""}>‹ 上一页</button>
        <span class="pager-info">${updatesPage} / ${totalPages}</span>
        <button class="btn btn-sm" data-pg="${updatesPage + 1}" ${updatesPage >= totalPages ? "disabled" : ""}>下一页 ›</button>
        <button class="btn btn-sm" data-pg="${totalPages}" ${updatesPage >= totalPages ? "disabled" : ""}>末页</button>
      </div>
    ` : "";

    updatesList.innerHTML = cardsHtml + pagerHtml;
    updatesList._items = pageItems;
    if (scrollTop) {
      const sec = document.getElementById("view-updates");
      if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
      else window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  if (updatesList) {
    updatesList.addEventListener("click", (e) => {
      const pgBtn = e.target.closest("button[data-pg]");
      if (!pgBtn || pgBtn.disabled) return;
      const target = Number(pgBtn.dataset.pg);
      if (target && target !== updatesPage) {
        updatesPage = target;
        renderUpdatesPage(true);
      }
    });
  }

  async function loadUpdates() {
    if (!updatesList) return;
    try {
      const resp = await fetch("updates.json", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      if (data.profile_url && jikeProfileBtn) jikeProfileBtn.href = data.profile_url;
      updatesAllItems = Array.isArray(data.items) ? data.items : [];
      updatesSyncedAt = data.updated_at || "";
      updatesPage = 1;
      renderUpdatesPage(false);
    } catch (err) {
      updatesMeta.textContent = "暂未读取到动态文件";
      updatesList.innerHTML = `<div class="empty">当前环境暂无法加载 <code>updates.json</code>，请部署到 Cloudflare Pages 或通过本地服务访问。</div>`;
    }
  }
  loadUpdates();

  // --- 图片灯箱预览（小程序内直接放大查看，不跳外链弹窗） ---
  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lbImg");
  const lbCounter = document.getElementById("lbCounter");
  const lbRaw = document.getElementById("lbRaw");
  const lbClose = document.getElementById("lbClose");
  const lbPrev = document.getElementById("lbPrev");
  const lbNext = document.getElementById("lbNext");
  let lbList = [];
  let lbIndex = 0;

  function renderLightbox(customHint, rawHref) {
    if (!lbList.length) return;
    const src = lbList[lbIndex];
    const isInline = typeof src === "string" && (src.startsWith("data:") || src.startsWith("blob:"));
    lbImg.src = src;
    lbRaw.href = rawHref || (isInline ? "#" : src);
    lbRaw.download = isInline ? lastCardFilename : "";
    lbRaw.textContent = isInline ? "保存 / 下载 PNG" : "查看原图 ↗";
    lbRaw.style.display = (isInline && !rawHref) ? "none" : "";
    lbCounter.textContent = customHint || (lbList.length > 1 ? `${lbIndex + 1} / ${lbList.length}` : "下滑或点 ✕ 关闭");
    lbPrev.classList.toggle("hidden", lbList.length <= 1);
    lbNext.classList.toggle("hidden", lbList.length <= 1);
  }
  function openLightbox(list, idx, customHint, rawHref) {
    lbList = list;
    lbIndex = idx || 0;
    renderLightbox(customHint, rawHref);
    lightbox.classList.add("open");
  }
  function closeLightbox() {
    lightbox.classList.remove("open");
    lightbox.style.background = "";
    lbImg.style.transition = "";
    lbImg.style.transform = "";
    lbImg.style.opacity = "";
    if (lbImg.src && lbImg.src.startsWith("blob:")) {
      const old = lbImg.src;
      setTimeout(() => URL.revokeObjectURL(old), 300);
    }
    lbImg.src = "";
  }
  if (updatesList && lightbox) {
    updatesList.addEventListener("click", (e) => {
      const img = e.target.closest("img[data-lb-item]");
      if (!img) return;
      const it = (updatesList._items || [])[Number(img.dataset.lbItem)];
      const imgs = it && Array.isArray(it.images) ? it.images.slice(0, 9) : [img.src];
      openLightbox(imgs, Number(img.dataset.lbIdx) || 0);
    });
    lbClose.addEventListener("click", closeLightbox);
    lbPrev.addEventListener("click", (e) => { e.stopPropagation(); lbIndex = (lbIndex - 1 + lbList.length) % lbList.length; renderLightbox(); });
    lbNext.addEventListener("click", (e) => { e.stopPropagation(); lbIndex = (lbIndex + 1) % lbList.length; renderLightbox(); });
    lightbox.addEventListener("click", (e) => { if (e.target === lightbox) closeLightbox(); });

    // 手机手势：下滑跟手关闭 + 多图左右滑切换
    let tsX = 0, tsY = 0, dX = 0, dY = 0, tracking = false;
    lightbox.addEventListener("touchstart", (e) => {
      if (e.touches.length !== 1) return;
      tracking = true;
      tsX = e.touches[0].clientX;
      tsY = e.touches[0].clientY;
      dX = 0;
      dY = 0;
      lbImg.style.transition = "none";
    }, { passive: true });
    lightbox.addEventListener("touchmove", (e) => {
      if (!tracking || e.touches.length !== 1) return;
      dX = e.touches[0].clientX - tsX;
      dY = e.touches[0].clientY - tsY;
      if (dY > 0 && Math.abs(dY) > Math.abs(dX)) {
        e.preventDefault();
        const ratio = Math.min(1, dY / 280);
        lbImg.style.transform = `translateY(${dY}px) scale(${1 - ratio * 0.16})`;
        lbImg.style.opacity = String(1 - ratio * 0.35);
        lightbox.style.background = `rgba(12, 12, 12, ${(0.92 * (1 - ratio * 0.7)).toFixed(2)})`;
      }
    }, { passive: false });
    lightbox.addEventListener("touchend", () => {
      if (!tracking) return;
      tracking = false;
      if (dY > 90 && Math.abs(dY) > Math.abs(dX)) {
        closeLightbox();
        return;
      }
      if (lbList.length > 1 && Math.abs(dX) > 60 && Math.abs(dX) > Math.abs(dY)) {
        lbIndex = dX < 0 ? (lbIndex + 1) % lbList.length : (lbIndex - 1 + lbList.length) % lbList.length;
        renderLightbox();
      }
      lbImg.style.transition = "transform 0.18s ease, opacity 0.18s ease";
      lbImg.style.transform = "";
      lbImg.style.opacity = "";
      lightbox.style.background = "";
    });
    document.addEventListener("keydown", (e) => {
      if (!lightbox.classList.contains("open")) return;
      if (e.key === "Escape") closeLightbox();
      else if (e.key === "ArrowLeft" && lbList.length > 1) { lbIndex = (lbIndex - 1 + lbList.length) % lbList.length; renderLightbox(); }
      else if (e.key === "ArrowRight" && lbList.length > 1) { lbIndex = (lbIndex + 1) % lbList.length; renderLightbox(); }
    });
  }

  // --- 6. 生平（维基百科词条缓存） ---
  const bioMeta = document.getElementById("bioMeta");
  const bioSourceLink = document.getElementById("bioSourceLink");
  const bioToc = document.getElementById("bioToc");
  const bioContent = document.getElementById("bioContent");

  const bioExtras = document.getElementById("bioExtras");

  async function loadBioExtras() {
    if (!bioExtras) return;
    try {
      const resp = await fetch("extras.json", { cache: "no-store" });
      if (!resp.ok) return;
      const ex = await resp.json();
      const books = Array.isArray(ex.books) ? ex.books : [];
      const rights = Array.isArray(ex.rights_timeline) ? ex.rights_timeline : [];
      const arts = Array.isArray(ex.articles) ? ex.articles : [];

      bioExtras.innerHTML = `
        <div id="bio-ext-books" class="extra-card">
          <h2>书目与纸质发行物</h2>
          ${books.map((b) => `
            <div class="extra-item">
              <div class="extra-top">
                <span class="extra-title">${escapeHtml(b.title)}</span>
                <span class="badge">${escapeHtml(b.year)} · ${escapeHtml(b.tag)}</span>
              </div>
              <div class="extra-desc">${escapeHtml(b.desc)}</div>
            </div>
          `).join("")}
        </div>
        <div id="bio-ext-rights" class="extra-card">
          <h2>著作权维权时间线</h2>
          <div class="extra-tl">
            ${rights.map((r) => `
              <div class="extra-tl-item">
                <div class="extra-tl-date">${escapeHtml(r.date)}</div>
                <div class="extra-desc">${escapeHtml(r.text)}</div>
              </div>
            `).join("")}
          </div>
        </div>
        <div id="bio-ext-articles" class="extra-card">
          <h2>代表性文字与公开报道</h2>
          ${arts.map((a) => `
            <div class="extra-item">
              <div class="extra-top">
                <span class="extra-title">${escapeHtml(a.title)}</span>
                <span class="badge">${escapeHtml(a.year)} · ${escapeHtml(a.source)}</span>
              </div>
              <div class="extra-desc">${escapeHtml(a.desc)}${a.tab ? ` <button class="btn btn-sm" data-jump-tab="${escapeHtml(a.tab)}" style="margin-left:6px;">去浏览 →</button>` : ""}</div>
            </div>
          `).join("")}
        </div>
      `;
      bioExtras.addEventListener("click", (e) => {
        const jb = e.target.closest("button[data-jump-tab]");
        if (jb) {
          switchTab(jb.dataset.jumpTab);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
      });
    } catch {}
  }

  async function loadBio() {
    if (!bioContent) return;
    try {
      const resp = await fetch("bio.json", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      if (data.url && bioSourceLink) bioSourceLink.href = data.url;
      if (bioMeta) {
        bioMeta.textContent = `来源：${data.source || "维基百科"}（${data.license || "CC BY-SA 4.0"}）${data.updated_at ? ` · 归档日期 ${data.updated_at}` : ""}`;
      }
      const sections = Array.isArray(data.sections) ? data.sections : [];
      const h2List = sections.map((s, i) => ({ s, id: `bio-sec-${i}` })).filter((x) => x.s.level === 2);
      if (bioToc) {
        bioToc.innerHTML = h2List.map((x) => `<a class="chip" href="#${x.id}">${escapeHtml(x.s.heading)}</a>`).join("")
          + `<a class="chip" href="#bio-ext-books">书目清单</a>`
          + `<a class="chip" href="#bio-ext-rights">维权时间线</a>`
          + `<a class="chip" href="#bio-ext-articles">报道与长文</a>`;
      }
      let htmlOut = "";
      if (Array.isArray(data.summary) && data.summary.length) {
        htmlOut += `<div class="bio-summary">${data.summary.map((p) => `<p>${escapeHtml(p)}</p>`).join("")}</div>`;
      }
      sections.forEach((s, i) => {
        const cls = s.level === 2 ? "bio-h2" : "bio-h3";
        htmlOut += `<h${s.level} id="bio-sec-${i}" class="${cls}">${escapeHtml(s.heading)}</h${s.level}>`;
        if (Array.isArray(s.paragraphs)) {
          htmlOut += s.paragraphs.filter((p) => !/^=+$/.test(p.trim())).map((p) => `<p>${escapeHtml(p)}</p>`).join("");
        }
      });
      htmlOut += `<div class="bio-footer">内容整理自 <a href="${escapeHtml(data.url || "https://zh.wikipedia.org/wiki/%E6%9D%8E%E5%BF%97")}" target="_blank" rel="noopener" style="color:var(--accent);">中文维基百科「${escapeHtml(data.title || "李志")}」词条</a>，遵循 ${escapeHtml(data.license || "CC BY-SA 4.0")} 许可协议。</div>`;
      bioContent.innerHTML = htmlOut;
    } catch (err) {
      bioContent.innerHTML = `<div class="empty">暂无法加载简介文件 <code>bio.json</code>。</div>`;
    }
  }
  loadBio();
  loadBioExtras();
})();
