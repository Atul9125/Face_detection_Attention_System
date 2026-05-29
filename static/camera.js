const TOTAL = 15;
let stream = null;
let captured = [];        // Sirf valid photos (OpenCV detected)
let allSnapped = [];      // Saari li gayi photos (valid + invalid)
let captureInterval = null;
let studentData = {};
let prevImageData = null;
let lastCaptureTime = 0;
let isCapturing = false;
let validating = false;   // Ek photo validate ho rahi hai — wait karo

function startRegistration() {
    const naam        = document.getElementById('naam').value.trim();
    const enrollment  = document.getElementById('enrollment').value.trim();
    const branch      = document.getElementById('branch').value;
    const year        = document.getElementById('year').value;
    const section     = document.getElementById('section').value;
    const parentEmail = document.getElementById('parentEmail').value.trim();
    const errorMsg    = document.getElementById('errorMsg');

    if (!naam || !enrollment || !branch || !year || !section || !parentEmail) {
        errorMsg.textContent = '* Naam, Enrollment, Branch, Year, Section aur Parents Email zaruri hai!';
        return;
    }

    errorMsg.textContent = '';

    studentData = {
        naam, enrollment, branch, year, section,
        phone:        document.getElementById('phone').value.trim(),
        email:        document.getElementById('email').value.trim(),
        parent_email: parentEmail,
        parent_phone: document.getElementById('parentPhone').value.trim()
    };

    document.getElementById('studentName').textContent =
        naam + ' — ' + branch + ' ' + year + ' Year | Sec-' + section;
    document.getElementById('cameraBox').style.display = 'block';
    document.getElementById('cameraBox').scrollIntoView({ behavior: 'smooth' });

    openCamera();
}

async function openCamera() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: 640, height: 480 },
            audio: false
        });
        document.getElementById('video').srcObject = stream;
        updateStatus('ready', '✅ Camera ready! Chehra hilayein — Left, Right, Upar, Neeche...');
        setTimeout(startCapture, 2000);
    } catch (err) {
        updateStatus('error', '❌ Camera nahi mila! Permission allow karein.');
    }
}

function startCapture() {
    prevImageData = null;
    lastCaptureTime = 0;
    isCapturing = true;
    validating = false;

    updateStatus('scanning', `🔍 Chehra dikhao! ${captured.length}/${TOTAL} complete...`);

    captureInterval = setInterval(() => {
        if (!isCapturing) return;
        if (validating) return;  // Validate ho rahi hai — wait karo
        checkAndCapture();
    }, 200);
}

function checkAndCapture() {
    const video = document.getElementById('video');
    if (!video || video.readyState < 2) return;

    const smallCanvas = document.createElement('canvas');
    smallCanvas.width = 320;
    smallCanvas.height = 240;
    const smallCtx = smallCanvas.getContext('2d');
    smallCtx.drawImage(video, 0, 0, 320, 240);
    const currentImageData = smallCtx.getImageData(0, 0, 320, 240).data;

    const now = Date.now();

    if (prevImageData === null) {
        prevImageData = currentImageData;
        snapAndValidate(video);
        lastCaptureTime = now;
        return;
    }

    if (now - lastCaptureTime < 1500) return;

    const movement = calculateMovement(prevImageData, currentImageData);

    // DEBUG — console mein movement value dikhegi
    console.log("Movement:", movement);

    if (movement > 20) {
        prevImageData = currentImageData;
        lastCaptureTime = now;
        snapAndValidate(video);
    } else {
        updateStatus('guide',
            `⚠️ ${captured.length}/${TOTAL} — Chehra hilao! Left... Right... Upar... Neeche...`
        );
    }
}

function calculateMovement(prev, current) {
    let diff = 0;
    let count = 0;

    // Sirf center area check
    for (let y = 40; y < 200; y++) {
        for (let x = 80; x < 240; x++) {
            const i = (y * 320 + x) * 4;
            diff += Math.abs(prev[i]   - current[i]);
            diff += Math.abs(prev[i+1] - current[i+1]);
            diff += Math.abs(prev[i+2] - current[i+2]);
            count++;
        }
    }

    return diff / count;
}

async function snapAndValidate(video) {
    validating = true;  // Aur photos mat lo abhi

    // Full photo lo
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext('2d');
    ctx.save();
    ctx.scale(-1, 1);
    ctx.drawImage(video, -640, 0, 640, 480);
    ctx.restore();

    const dataUrl = canvas.toDataURL('image/jpeg', 0.9);

    // Server pe check karo — chehra hai ya nahi
    try {
        const response = await fetch('/check-face', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ image: dataUrl })
        });
        const result = await response.json();

        if (result.face_found) {
            // Valid photo — add karo
            captured.push(dataUrl);

            // Flash
            const flash = document.getElementById('flash');
            flash.classList.add('go');
            setTimeout(() => flash.classList.remove('go'), 80);

            // Progress
            const pct = (captured.length / TOTAL) * 100;
            document.getElementById('progressBar').style.width = pct + '%';

            // Thumbnail
            const img = document.createElement('img');
            img.src = dataUrl;
            document.getElementById('thumbnails').appendChild(img);

            const remaining = TOTAL - captured.length;

            if (captured.length >= TOTAL) {
                // 15 complete!
                clearInterval(captureInterval);
                isCapturing = false;
                captureDone();
            } else {
                updateStatus('progress',
                    `✅ ${captured.length}/${TOTAL} — ${remaining} aur chahiye! Hilate rahein...`
                );
            }
        } else {
            // Chehra detect nahi hua — count nahi badhega
            updateStatus('noface',
                `❌ ${captured.length}/${TOTAL} — Chehra sahi nahi! Seedha camera dekho...`
            );
        }
    } catch (err) {
        // Server error — skip karo
        updateStatus('error', '⚠️ Server se connect nahi hua...');
    }

    validating = false;  // Ab agle photo ke liye ready
}

function captureDone() {
    if (stream) {
        stream.getTracks().forEach(t => t.stop());
        stream = null;
    }

    if (captured.length < TOTAL) {
        // Kam photos — incomplete box dikhao
        showIncompleteBox();
    } else {
        // 15 complete — server ko bhejo
        updateStatus('ready', `✅ ${captured.length} photos complete! Server pe bhej rahe hain...`);
        sendToServer();
    }
}

function showIncompleteBox() {
    const got = captured.length;
    const remain = TOTAL - got;

    document.getElementById('incompleteBox').style.display = 'block';
    document.getElementById('gotCount').textContent = got;
    document.getElementById('remainCount').textContent = remain;
    document.getElementById('incompleteTitle').textContent =
        `⚠️ Sirf ${got} Photos Sahi Aayi!`;
    document.getElementById('incompleteBar').style.width =
        (got / TOTAL * 100) + '%';

    updateStatus('guide', `${got}/15 photos sahi — ${remain} aur chahiye!`);
}

async function retryCapture() {
    document.getElementById('incompleteBox').style.display = 'none';
    updateStatus('ready',
        `📷 Camera phir shuru — ${captured.length} photos pehle se hain, ${TOTAL - captured.length} aur lo!`
    );

    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: 640, height: 480 },
            audio: false
        });
        document.getElementById('video').srcObject = stream;

        // Captured photos RAKHO — wahi se shuru
        prevImageData = null;
        lastCaptureTime = 0;
        isCapturing = true;
        validating = false;

        setTimeout(startCapture, 2000);

    } catch (err) {
        updateStatus('error', '❌ Camera nahi mila!');
    }
}

function updateStatus(type, message) {
    const status = document.getElementById('status');
    status.textContent = message;
    const colors = {
        'ready':    '#1D9E75',
        'progress': '#1D9E75',
        'guide':    '#BA7517',
        'noface':   '#E24B4A',
        'error':    '#E24B4A',
        'scanning': '#185FA5'
    };
    status.style.color = colors[type] || '#333';
}

async function sendToServer() {
    const payload = { student: studentData, photos: captured };

    try {
        const response = await fetch('/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (result.success) {
            document.getElementById('cameraBox').style.display = 'none';
            document.getElementById('successBox').style.display = 'block';
            document.getElementById('successMsg').textContent =
                studentData.naam + ' (' + studentData.enrollment + ') successfully register hua!';
        } else {
            updateStatus('error', '❌ Error: ' + result.message);
        }
    } catch (err) {
        updateStatus('error', '❌ Server se connect nahi hua!');
    }
}

function cancelRegistration() {
    clearInterval(captureInterval);
    isCapturing = false;
    validating = false;
    captured = [];
    if (stream) {
        stream.getTracks().forEach(t => t.stop());
        stream = null;
    }
    prevImageData = null;
    document.getElementById('cameraBox').style.display = 'none';
    document.getElementById('incompleteBox').style.display = 'none';
    document.getElementById('progressBar').style.width = '0%';
    document.getElementById('thumbnails').innerHTML = '';
}

function resetForm() {
    document.getElementById('successBox').style.display = 'none';
    document.getElementById('naam').value = '';
    document.getElementById('enrollment').value = '';
    document.getElementById('branch').value = '';
    document.getElementById('year').value = '';
    document.getElementById('section').value = '';
    document.getElementById('phone').value = '';
    document.getElementById('email').value = '';
    document.getElementById('parentEmail').value = '';   // ← add karo
    document.getElementById('parentPhone').value = '';   // ← add karo
    captured = [];
    studentData = {};
    prevImageData = null;
    window.scrollTo({ top: 0, behavior: 'smooth' });
}