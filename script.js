let currentUser = null;
let currentRole = null;
let cropper = null;

window.onload = async function() {
    if(localStorage.getItem('darkMode') === 'true') {
        document.body.classList.add('dark-mode');
    }
    try {
        await checkSession();
        await loadSiteContent();
        await loadSchedule();
    } catch (e) { console.error(e); }
    showPage('home');
};

function toggleDarkMode() {
    document.body.classList.toggle('dark-mode');
    localStorage.setItem('darkMode', document.body.classList.contains('dark-mode'));
}

function showPage(pageId) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active-page'));
    document.getElementById(pageId).classList.add('active-page');
    document.querySelectorAll('.nav-links li').forEach(li => li.classList.remove('active'));
    const nav = document.getElementById('nav-' + pageId);
    if(nav) nav.classList.add('active');

    if(pageId === 'gallery') loadGallery();
    if(pageId === 'guestbook') loadComments();
    if(pageId === 'booking') loadSchedule();
    if(pageId === 'services') loadServicesAndGear();
    if(pageId === 'events') loadEvents();
    if(pageId === 'membership' && ['admin', 'super_admin'].includes(currentRole)) {
        loadAdminData();
        loadAdminEvents();
        if(currentRole === 'super_admin') {
            loadUserList();
            loadAdminServicesAndGear();
            loadAdminPhotographers();
        }
    }
}

async function checkSession() {
    try {
        const res = await fetch('/api/check_session');
        const data = await res.json();
        if (data.is_login) {
            currentUser = data.username;
            currentRole = data.role;
            updateUIForLogin();
        }
    } catch (e) {}
}

function updateUIForLogin() {
    document.getElementById('auth-title').innerText = `当前: ${currentUser} (${currentRole})`;
    document.getElementById('btn-login').style.display = 'none';
    const panel = document.getElementById('admin-panel');
    const badge = document.getElementById('admin-badge');
    if(['admin', 'super_admin'].includes(currentRole)) {
        panel.style.display = 'block';
        document.querySelectorAll('.admin-col').forEach(c => c.style.display = 'table-cell');
        badge.innerText = currentRole === 'super_admin' ? "SUPER BOSS PANEL" : "ADMIN PANEL";
        badge.style.background = currentRole === 'super_admin' ? "red" : "black";
        document.getElementById('cms-section').style.display = currentRole === 'super_admin' ? 'block' : 'none';
        loadAdminData();
        if(currentRole === 'super_admin') loadUserList();
    }
}

async function handleLogin() {
    const u = document.getElementById('auth-user').value;
    const p = document.getElementById('auth-pass').value;
    const res = await fetch('/api/login', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ username: u, password: p }) });
    const data = await res.json();
    if(res.ok) {
        currentUser = data.username; currentRole = data.role;
        alert(`登录成功: ${data.role}`); updateUIForLogin(); showPage('membership');
    } else { alert(data.message); }
}

async function handleRegister() {
    const u = document.getElementById('auth-user').value;
    const p = document.getElementById('auth-pass').value;
    const res = await fetch('/api/register', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ username: u, password: p }) });
    alert((await res.json()).message);
}

// 画廊：加载、删除、查看
let allPhotos = [];
let currentFilter = 'all';

async function loadGallery() {
    try {
        const res = await fetch('/api/gallery');
        allPhotos = await res.json();
        renderGallery();
    } catch(e) {}
}

function renderGallery() {
    const container = document.getElementById('gallery-list');
    const filtered = currentFilter === 'all' ? allPhotos : allPhotos.filter(p => p.category === currentFilter);

    container.innerHTML = filtered.length ? '' : '<p>暂无图片</p>';
    filtered.forEach(p => {
        let delBtn = '';
        if(['admin', 'super_admin'].includes(currentRole)) {
            delBtn = `<button class="del-photo-btn" onclick="event.stopPropagation(); deleteGalleryPhoto(${p.id})">DELETE</button>`;
        }
        container.innerHTML += `
            <div class="gallery-item">
                ${delBtn}
                <img src="${p.url}" loading="lazy" onclick="viewImage('${p.url}')">
                <div style="font-size:0.8rem; padding-top:5px; display:flex; justify-content:space-between;">
                    <span>By: ${p.uploader}</span>
                    <span style="background:var(--accent-yellow); padding:0 5px;">${p.category || 'general'}</span>
                </div>
            </div>`;
    });
}

function filterGallery(category, btn) {
    currentFilter = category;
    document.querySelectorAll('.filter-buttons button').forEach(b => b.classList.remove('active'));
    if(btn) btn.classList.add('active');
    renderGallery();
}

async function deleteGalleryPhoto(id) {
    if(!confirm("删除此图？")) return;
    const res = await fetch(`/api/gallery/${id}`, { method: 'DELETE' });
    if(res.ok) { alert("已删除"); loadGallery(); }
}

function viewImage(url) {
    const box = document.getElementById('lightbox');
    document.getElementById('lightbox-img').src = url;
    box.style.display = 'flex';
}
function closeView() { document.getElementById('lightbox').style.display = 'none'; }

// 上传
async function uploadFile(inputId, type, extraData, callback) {
    if (!currentUser) return alert("请登录");
    const file = document.getElementById(inputId).files[0];
    if(!file) return alert("请选择文件");
    const formData = new FormData();
    formData.append('file', file);
    formData.append('type', type);
    if(extraData) {
        for(let key in extraData) formData.append(key, extraData[key]);
    }

    try {
        const res = await fetch('/api/upload', { method: 'POST', body: formData });
        const data = await res.json();
        if(res.ok && callback) callback(data.url);
        else alert(data.message);
    } catch(e) { alert("上传错误"); }
}
async function uploadGalleryPhoto() {
    const cat = document.getElementById('gallery-category').value;
    await uploadFile('gallery-upload', 'gallery', {category: cat}, () => { alert("上传成功，待审核"); loadGallery(); });
}

// 排班 & 日历
let currentYear = new Date().getFullYear();
let currentMonth = new Date().getMonth(); // 0-11
let allSchedules = [];

async function addSchedule() {
    const data = {
        type: document.getElementById('s_type').value, studio: document.getElementById('s_studio').value,
        date: document.getElementById('s_date').value, time_slot: document.getElementById('s_time').value,
        photographer: document.getElementById('s_photographer').value, model_name: document.getElementById('s_model').value,
        qq_number: document.getElementById('s_qq').value, role_name: document.getElementById('s_role').value
    };
    if(!data.date) return alert("日期必填");
    const res = await fetch('/api/admin/schedule', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data) });
    if(res.ok) { alert("排班添加成功"); loadSchedule(); } else { alert("失败"); }
}

async function loadSchedule() {
    // Load Photographers Profile First
    const pRes = await fetch('/api/photographers');
    const photogs = await pRes.json();
    const pBar = document.getElementById('photographers-bar');
    if(pBar) {
        pBar.innerHTML = photogs.map(p => `
            <div class="photographer-card">
                <img src="${p.avatar_url || 'https://via.placeholder.com/80'}" class="photographer-avatar">
                <div style="font-weight:bold;">${p.name}</div>
                <div style="font-size:0.8rem;">${p.bio}</div>
            </div>
        `).join('');
    }

    // Load Schedule Data
    const res = await fetch('/api/schedule');
    allSchedules = await res.json();
    renderCalendar(currentYear, currentMonth);
}

function renderCalendar(year, month) {
    const date = new Date(year, month, 1);
    const monthName = date.toLocaleString('default', { month: 'long', year: 'numeric' });
    document.getElementById('current-month-label').innerText = monthName;

    const calendarView = document.getElementById('calendar-view');
    calendarView.innerHTML = '';

    // Days in Month
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const firstDayIndex = date.getDay(); // 0=Sun

    // Empty slots
    for(let i=0; i<firstDayIndex; i++) {
        calendarView.innerHTML += `<div class="calendar-day empty"></div>`;
    }

    // Days
    for(let i=1; i<=daysInMonth; i++) {
        // Format date string YYYY-MM-DD to match DB
        const monthStr = (month + 1).toString().padStart(2, '0');
        const dayStr = i.toString().padStart(2, '0');
        const dateStr = `${year}-${monthStr}-${dayStr}`;

        // Filter schedules for this day
        const daySchedules = allSchedules.filter(s => s.date === dateStr);

        let content = `<div class="day-number">${i}</div>`;
        daySchedules.forEach(s => {
             const delBtn = ['admin', 'super_admin'].includes(currentRole) ? `<span onclick="event.stopPropagation();deleteSchedule(${s.id})" style="color:red;cursor:pointer;float:right;">×</span>` : '';
             content += `<div class="schedule-item" title="${s.time_slot} ${s.photographer}">${s.time_slot} ${s.photographer} ${delBtn}</div>`;
        });

        calendarView.innerHTML += `<div class="calendar-day" onclick="openScheduleModal('${dateStr}')">${content}</div>`;
    }
}

function openScheduleModal(dateStr) {
    const daySchedules = allSchedules.filter(s => s.date === dateStr);
    const modal = document.getElementById('schedule-modal');
    const body = document.getElementById('schedule-modal-body');

    if(daySchedules.length === 0) {
        body.innerHTML = `<p>No schedules for ${dateStr}</p>`;
    } else {
        body.innerHTML = daySchedules.map(s => `
            <div style="border-bottom:2px dashed var(--main-black); padding-bottom:10px; margin-bottom:10px;">
                <div><b>TIME:</b> ${s.time_slot}</div>
                <div><b>TYPE:</b> ${s.type} @ ${s.studio}</div>
                <div><b>PHOTOGRAPHER:</b> ${s.photographer}</div>
                <div><b>MODEL:</b> ${s.model_name} (${s.qq_number})</div>
                <div><b>ROLE:</b> ${s.role_name}</div>
            </div>
        `).join('');
    }
    modal.style.display = 'flex';
}
function closeScheduleModal() { document.getElementById('schedule-modal').style.display = 'none'; }

function changeMonth(offset) {
    currentMonth += offset;
    if(currentMonth > 11) { currentMonth = 0; currentYear++; }
    if(currentMonth < 0) { currentMonth = 11; currentYear--; }
    renderCalendar(currentYear, currentMonth);
}

async function deleteSchedule(id) { if(confirm("删除?")) { await fetch(`/api/admin/schedule/${id}`, { method: 'DELETE' }); loadSchedule(); } }

// Photographer Admin
async function loadAdminPhotographers() {
    const res = await fetch('/api/photographers');
    const ps = await res.json();
    const list = document.getElementById('admin-photog-list');
    list.innerHTML = ps.map(p => `
        <div style="border-bottom:1px solid #eee; padding:5px; display:flex; justify-content:space-between;">
            <span><b>${p.name}</b></span>
            <button style="color:red;" onclick="deletePhotographer(${p.id})">DEL</button>
        </div>
    `).join('');
}
async function addPhotographer() {
    const name = document.getElementById('new-photog-name').value;
    const bio = document.getElementById('new-photog-bio').value;
    const avatar = document.getElementById('new-photog-avatar').value;
    if(!name) return alert("Name required");
    await fetch('/api/admin/photographers', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ name, bio, avatar_url: avatar }) });
    loadAdminPhotographers();
}
async function deletePhotographer(id) {
    if(confirm("Delete?")) { await fetch(`/api/admin/photographers/${id}`, { method: 'DELETE' }); loadAdminPhotographers(); }
}

// Event Logic
async function loadEvents() {
    const res = await fetch('/api/events');
    const events = await res.json();
    const list = document.getElementById('events-list');
    if(!events.length) { list.innerHTML = '<p>暂无活动</p>'; return; }
    list.innerHTML = events.map(e => `
        <div style="border:3px solid var(--main-black); padding:20px; background:var(--card-bg); color:var(--text-color); box-shadow:6px 6px 0 var(--accent-blue);">
            <div style="border-bottom:2px solid var(--main-black); font-weight:bold; margin-bottom:10px; font-size:1.2rem;">
                ${e.title} <span style="float:right; font-size:0.8rem; background:var(--accent-yellow); color:#1a1a1a; padding:2px;">${e.date}</span>
            </div>
            ${e.image_url ? `<img src="${e.image_url}" style="max-width:100%; border:2px solid var(--main-black); margin-bottom:10px; display:block;">` : ''}
            <div style="white-space: pre-wrap;">${e.content}</div>
        </div>
    `).join('');
}

async function loadAdminEvents() {
    const res = await fetch('/api/events');
    const events = await res.json();
    const list = document.getElementById('admin-event-list');
    list.innerHTML = events.map(e => `
        <div style="border-bottom:1px solid #eee; padding:5px; display:flex; justify-content:space-between;">
            <span>${e.title} (${e.date})</span>
            <button style="color:red;" onclick="deleteEvent(${e.id})">DEL</button>
        </div>
    `).join('');
}

async function addEvent() {
    const title = document.getElementById('new-event-title').value;
    const content = document.getElementById('new-event-content').value;
    const fileInput = document.getElementById('new-event-image');

    if(!title) return alert("Title required");

    let imageUrl = '';
    if(fileInput.files.length > 0) {
        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        formData.append('type', 'event');
        try {
            const res = await fetch('/api/upload', { method: 'POST', body: formData });
            if(res.ok) {
                imageUrl = (await res.json()).url;
            } else {
                return alert("Image upload failed");
            }
        } catch(e) { return alert("Image upload error"); }
    }

    await fetch('/api/admin/events', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ title, content, image_url: imageUrl })
    });

    document.getElementById('new-event-title').value = '';
    document.getElementById('new-event-content').value = '';
    fileInput.value = '';
    loadAdminEvents();
}

async function deleteEvent(id) {
    if(confirm("Delete Event?")) { await fetch(`/api/admin/events/${id}`, { method: 'DELETE' }); loadAdminEvents(); }
}

// BOSS 管理
async function createStaff() {
    const u = document.getElementById('new-staff-user').value;
    const p = document.getElementById('new-staff-pass').value;
    if(!u||!p) return alert("请输入");
    const res = await fetch('/api/admin/create_staff', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ username: u, password: p }) });
    alert((await res.json()).message);
    if(res.ok) { document.getElementById('new-staff-user').value=''; loadUserList(); }
}

async function loadUserList() {
    const res = await fetch('/api/admin/users');
    const div = document.getElementById('user-list-area');
    div.innerHTML = '';
    (await res.json()).forEach(u => {
        const del = u.role!=='super_admin' ? `<button onclick="deleteUser(${u.id})" style="color:red">删</button>` : '';
        div.innerHTML += `<div style="padding:5px; border-bottom:1px solid #eee; display:flex; justify-content:space-between;"><span>[${u.role}] ${u.username}</span> ${del}</div>`;
    });
}
async function deleteUser(id) { if(confirm("删除用户?")) { await fetch(`/api/admin/users/${id}`, { method: 'DELETE' }); loadUserList(); } }

// 裁切
function openCropper(input) {
    const file = input.files[0];
    if(!file) return;
    const reader = new FileReader();
    reader.onload = function(e) {
        document.getElementById('image-to-crop').src = e.target.result;
        document.getElementById('crop-modal').style.display = 'flex';
        if(cropper) cropper.destroy();
        cropper = new Cropper(document.getElementById('image-to-crop'), { viewMode: 1, autoCropArea: 1 });
    };
    reader.readAsDataURL(file);
}
function cancelCrop() { document.getElementById('crop-modal').style.display = 'none'; if(cropper) cropper.destroy(); }
function confirmCrop() {
    if(!cropper) return;
    cropper.getCroppedCanvas().toBlob(async (blob) => {
        const formData = new FormData();
        formData.append('file', blob, 'hero.jpg');
        formData.append('type', 'hero');
        const res = await fetch('/api/upload', { method: 'POST', body: formData });
        if(res.ok) {
            const data = await res.json();
            await fetch('/api/admin/update_content', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ hero_image_url: data.url }) });
            alert("更换成功"); cancelCrop(); loadSiteContent();
        }
    }, 'image/jpeg');
}

// 杂项
async function loadSiteContent() {
    const res = await fetch('/api/content');
    const d = await res.json();
    if(d.hero_title) document.getElementById('hero_title').innerText = d.hero_title;
    if(d.hero_image_url) { document.getElementById('hero_main_img').src = d.hero_image_url; document.getElementById('hero_main_img').style.display='block'; document.getElementById('hero_placeholder').style.display='none'; }
}

async function saveSiteContent() { await fetch('/api/admin/update_content', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ hero_title: document.getElementById('edit_hero_title').value }) }); alert("保存成功"); loadSiteContent(); }

async function loadAdminData() {
    const res = await fetch('/api/admin/pending_photos');
    const list = document.getElementById('admin-photo-list');
    list.innerHTML = '';
    (await res.json()).forEach(p => list.innerHTML += `<div style="border:1px solid #ccc;margin:5px;padding:5px;"><img src="${p.url}" style="height:50px;"> <button onclick="reviewPhoto(${p.id},'approve')">✔</button> <button onclick="reviewPhoto(${p.id},'reject')">✖</button></div>`);
}
async function reviewPhoto(id, action) { await fetch('/api/admin/review_photo', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ id, action }) }); loadAdminData(); }

// Services & Gear Logic
async function loadServicesAndGear() {
    // Public View
    const sRes = await fetch('/api/services');
    const services = await sRes.json();
    const sList = document.getElementById('services-list');
    if(sList) {
        sList.innerHTML = services.map(s => `
            <div style="border:3px solid var(--main-black); padding:20px; background:white; box-shadow:6px 6px 0 var(--accent-blue);">
                <h3 style="border-bottom:2px solid black; margin-bottom:10px;">${s.name}</h3>
                <div style="font-size:1.5rem; font-weight:bold; color:var(--accent-red); margin-bottom:10px;">${s.price}</div>
                <p>${s.description}</p>
                <button class="brutal-btn sm full" style="margin-top:15px;" onclick="showPage('booking')">BOOK NOW</button>
            </div>
        `).join('');
    }

    const gRes = await fetch('/api/gear');
    const gear = await gRes.json();
    const gBody = document.getElementById('gear-list-body');
    if(gBody) {
        gBody.innerHTML = gear.map(g => `<tr><td><b>${g.name}</b></td><td>${g.type}</td><td>${g.specs}</td></tr>`).join('');
    }
}

async function loadAdminServicesAndGear() {
    // Admin View
    const sRes = await fetch('/api/services');
    const services = await sRes.json();
    const sList = document.getElementById('admin-service-list');
    sList.innerHTML = services.map(s => `
        <div style="border-bottom:1px solid #eee; padding:5px; display:flex; justify-content:space-between;">
            <span><b>${s.name}</b> (${s.price})</span>
            <button style="color:red;" onclick="deleteService(${s.id})">DEL</button>
        </div>`).join('');

    const gRes = await fetch('/api/gear');
    const gear = await gRes.json();
    const gList = document.getElementById('admin-gear-list');
    gList.innerHTML = gear.map(g => `
        <div style="border-bottom:1px solid #eee; padding:5px; display:flex; justify-content:space-between;">
            <span>[${g.type}] ${g.name}</span>
            <button style="color:red;" onclick="deleteGear(${g.id})">DEL</button>
        </div>`).join('');
}

async function addService() {
    const name = document.getElementById('new-service-name').value;
    const price = document.getElementById('new-service-price').value;
    const desc = document.getElementById('new-service-desc').value;
    if(!name || !price) return alert("Name & Price required");
    await fetch('/api/admin/services', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ name, price, description: desc }) });
    loadAdminServicesAndGear();
    document.getElementById('new-service-name').value = '';
}
async function deleteService(id) {
    if(confirm("Delete Service?")) { await fetch(`/api/admin/services/${id}`, { method: 'DELETE' }); loadAdminServicesAndGear(); }
}

async function addGear() {
    const name = document.getElementById('new-gear-name').value;
    const type = document.getElementById('new-gear-type').value;
    const specs = document.getElementById('new-gear-specs').value;
    if(!name) return alert("Name required");
    await fetch('/api/admin/gear', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ name, type, specs }) });
    loadAdminServicesAndGear();
    document.getElementById('new-gear-name').value = '';
}
async function deleteGear(id) {
    if(confirm("Delete Gear?")) { await fetch(`/api/admin/gear/${id}`, { method: 'DELETE' }); loadAdminServicesAndGear(); }
}

async function addComment() {
    const v = document.getElementById('comment-input').value;
    if(v) {
        await fetch('/api/comments', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ content: v }) });
        document.getElementById('comment-input').value='';
        loadComments();
    }
}

async function loadComments() {
    const res = await fetch('/api/comments');
    const list = document.getElementById('commentsList');
    list.innerHTML = '';
    // Reverse to show oldest first (top) like a chat, or keep newest first?
    // Chats usually have newest at bottom. Let's reverse the array from API (which is desc)
    const comments = (await res.json()).reverse();

    comments.forEach(c => {
        const isMe = (currentUser && c.user === currentUser);
        const typeClass = isMe ? 'me' : 'other';

        list.innerHTML += `
            <div class="chat-bubble ${typeClass}">
                <span class="user">${c.user}</span>
                <div class="content">${c.content}</div>
                <span class="time">${c.time}</span>
            </div>`;
    });
    // Scroll to bottom
    list.scrollTop = list.scrollHeight;
}

function toggleAuthMode(mode) {
    const isLogin = mode === 'login';
    document.getElementById('btn-login').style.display = isLogin ? 'block' : 'none';
    document.getElementById('btn-register').style.display = isLogin ? 'none' : 'block';
    document.getElementById('auth-title').innerText = isLogin ? "用户登录" : "注册新账号";
}