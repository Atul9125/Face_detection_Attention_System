let stream = null;
let scanInterval = null;
let isScanning = false;
let lastMarkedTime = {};
let blinkFrames = [];
const SCAN_COOLDOWN = 5000;

function startScanner() {
    document.getElementById('startBtn').style.display = 'none';
    document.getElementById('stopBtn').style.display = 'flex';
    updateScanStatus('blue', '📷 Camera shuru ho raha hai...');
    openCamera();
}

async function openCamera() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: 640, height: 480 },
            audio: false
        });
        document.getElementById('video').srcObject = stream;
        isScanning = true;
        blinkFrames = [];
        updateScanStatus('amber', '👁️ Blink karein — Palkein jhapkao...');

        // 800ms mein scan — frames jaldi collect honge
        scanInterval = setInterval(scanFrame, 800);

    } catch (err) {
        updateScanStatus('red', '❌ Camera nahi mila! Permission allow karein.');
        resetButtons();
    }
}

function scanFrame() {
    if (!isScanning) return;

    const video = document.getElementById('video');
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 480;

    const ctx = canvas.getContext('2d');
    ctx.save();
    ctx.scale(-1, 1);
    ctx.drawImage(video, -640, 0, 640, 480);
    ctx.restore();

    const imageData = canvas.toDataURL('image/jpeg', 0.8);

    // Blink frames collect karo — last 15 rakho
    blinkFrames.push(imageData);
    if (blinkFrames.length > 15) blinkFrames.shift();

    updateScanStatus('amber', '👁️ Blink karein — Palkein jhapkao...');

    // Server ko bhejo — frames ke saath
    fetch('/recognize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageData, frames: blinkFrames })
    })
    .then(res => res.json())
    .then(result => {
        if (result.spoof) {
            updateScanStatus('red', '⚠️ Fake face detect hua! Blink karein...');
            document.getElementById('detectOverlay').style.display = 'none';
            return;
        }
        handleRecognitionResult(result);
    })
    .catch(err => {
        updateScanStatus('red', '❌ Server se connect nahi hua!');
    });
}

function handleRecognitionResult(result) {
    if (result.found) {
        const enrollment = result.enrollment;
        const now = Date.now();

        // Blink successful — frames reset karo
        blinkFrames = [];

        // Overlay dikhao
        document.getElementById('detectedName').textContent = result.naam;
        document.getElementById('detectedInfo').textContent =
            result.branch + ' | ' + result.year + ' Year | Sec-' + result.section;
        document.getElementById('detectedConf').textContent =
            'Match: ' + result.confidence + '%';
        document.getElementById('detectOverlay').style.display = 'block';

        // Cooldown check
        if (lastMarkedTime[enrollment] &&
            now - lastMarkedTime[enrollment] < SCAN_COOLDOWN) {
            updateScanStatus('green',
                '✅ ' + result.naam + ' — Pehle se scan hua hai!');
            return;
        }

        lastMarkedTime[enrollment] = now;

        // Flash
        const flash = document.getElementById('flash');
        flash.classList.add('go');
        setTimeout(() => flash.classList.remove('go'), 150);

        updateScanStatus('green',
            '✅ ' + result.naam + ' — Attendance mark ho gayi!');

        if (result.newly_marked) {
            addToTable(result);
        }

    } else {
        document.getElementById('detectOverlay').style.display = 'none';
        updateScanStatus('amber', '👁️ Blink karein — Palkein jhapkao...');
    }
}

function addToTable(result) {
    const tbody = document.getElementById('attendanceBody');

    const emptyMsg = tbody.querySelector('.empty-msg');
    if (emptyMsg) emptyMsg.parentElement.remove();

    const rowCount = tbody.querySelectorAll('tr').length + 1;

    const tr = document.createElement('tr');
    tr.className = 'new-entry';
    tr.innerHTML = `
        <td>${rowCount}</td>
        <td><strong>${result.naam}</strong></td>
        <td>${result.enrollment}</td>
        <td>${result.branch}</td>
        <td>${result.year} Year</td>
        <td>Sec-${result.section}</td>
        <td>${result.time}</td>
        <td><span class="status-present">Present ✓</span></td>
    `;
    tbody.appendChild(tr);

    const count = tbody.querySelectorAll('tr').length;
    document.getElementById('presentCount').textContent = count + ' Present';
}

function stopScanner() {
    isScanning = false;
    clearInterval(scanInterval);
    blinkFrames = [];
    if (stream) {
        stream.getTracks().forEach(t => t.stop());
        stream = null;
    }
    document.getElementById('detectOverlay').style.display = 'none';
    updateScanStatus('blue', '⏹ Scanner band ho gaya.');
    resetButtons();
}

function resetButtons() {
    document.getElementById('startBtn').style.display = 'flex';
    document.getElementById('stopBtn').style.display = 'none';
}

function updateScanStatus(color, message) {
    const el = document.getElementById('scanStatus');
    el.textContent = message;
    const colors = {
        'blue':  '#185FA5',
        'green': '#1D9E75',
        'red':   '#E24B4A',
        'amber': '#BA7517'
    };
    el.style.color = colors[color] || '#333';
}

function exportCSV() {
    window.open('/export-csv', '_blank');
}

document.addEventListener('DOMContentLoaded', () => {
    const now = new Date();
    const options = {
        weekday: 'long', year: 'numeric',
        month: 'long', day: 'numeric'
    };
    document.getElementById('todayDate').textContent =
        now.toLocaleDateString('hi-IN', options);

    loadTodayAttendance();
});

function loadTodayAttendance() {
    fetch('/today-attendance')
        .then(res => res.json())
        .then(data => {
            if (data.records && data.records.length > 0) {
                data.records.forEach(r => addToTable(r));
            }
        });
}