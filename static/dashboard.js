// Late time — 9:00 AM ke baad late
const LATE_HOUR = 9;
const LATE_MIN  = 30;

let allStudents  = {};   // Sab registered students
let todayRecords = {};   // Aaj ki attendance

document.addEventListener('DOMContentLoaded', () => {
    // Aaj ki date
    const now = new Date();
    document.getElementById('todayDate').textContent =
        now.toLocaleDateString('hi-IN', {
            weekday: 'long', year: 'numeric',
            month: 'long', day: 'numeric'
        });

    loadDashboard();
});

async function loadDashboard() {
    try {
        // Dono ek saath load karo
        const [studentsRes, attendanceRes] = await Promise.all([
            fetch('/all-students'),
            fetch('/today-attendance')
        ]);

        const studentsData    = await studentsRes.json();
        const attendanceData  = await attendanceRes.json();

        allStudents  = studentsData.students || {};
        todayRecords = {};

        // Attendance records ko enrollment key se store karo
        if (attendanceData.records) {
            attendanceData.records.forEach(r => {
                todayRecords[r.enrollment] = r;
            });
        }

        renderTable();
        updateStats();

    } catch (err) {
        console.error('Dashboard load error:', err);
    }
}

function getStatus(enrollment, time) {
    if (!todayRecords[enrollment]) return 'absent';

    if (!time) return 'present';

    const parts = time.split(':');
    const hour  = parseInt(parts[0]);
    const min   = parseInt(parts[1]);

    if (hour > LATE_HOUR || (hour === LATE_HOUR && min > LATE_MIN)) {
        return 'late';
    }
    return 'present';
}

function renderTable(filtered) {
    const tbody    = document.getElementById('dashboardBody');
    const students = filtered || Object.values(allStudents);

    if (students.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9" class="empty-msg">
                    Koi student nahi mila
                </td>
            </tr>`;
        return;
    }

    tbody.innerHTML = '';

    students.forEach((student, i) => {
        const record   = todayRecords[student.enrollment];
        const time     = record ? record.time : '--';
        const status   = getStatus(student.enrollment, record?.time);

        const statusBadge = {
            present: '<span class="status-present">Present ✓</span>',
            absent:  '<span class="status-absent">Absent ✗</span>',
            late:    '<span class="status-late">Late ⚠</span>'
        }[status];

        const actionBtn = status === 'absent'
            ? `<button class="btn-action" onclick="manualMark('${student.enrollment}')">
                + Mark Present
               </button>`
            : '—';

        const tr = document.createElement('tr');
        tr.dataset.enrollment = student.enrollment;
        tr.dataset.branch     = student.branch;
        tr.dataset.year       = student.year;
        tr.dataset.section    = student.section;
        tr.dataset.status     = status;

        tr.innerHTML = `
            <td>${i + 1}</td>
            <td><strong>${student.naam}</strong></td>
            <td>${student.enrollment}</td>
            <td>${student.branch}</td>
            <td>${student.year} Year</td>
            <td>Sec-${student.section}</td>
            <td>${time}</td>
            <td>${statusBadge}</td>
            <td>${actionBtn}</td>
        `;
        tbody.appendChild(tr);
    });
}

function updateStats() {
    const total   = Object.keys(allStudents).length;
    const present = Object.values(allStudents).filter(s =>
        todayRecords[s.enrollment] &&
        getStatus(s.enrollment, todayRecords[s.enrollment]?.time) === 'present'
    ).length;
    const late    = Object.values(allStudents).filter(s =>
        getStatus(s.enrollment, todayRecords[s.enrollment]?.time) === 'late'
    ).length;
    const absent  = total - present - late;

    document.getElementById('totalCount').textContent   = total;
    document.getElementById('presentCount').textContent = present;
    document.getElementById('absentCount').textContent  = absent;
    document.getElementById('lateCount').textContent    = late;
}

function filterTable() {
    const search  = document.getElementById('searchBox').value.toLowerCase();
    const branch  = document.getElementById('filterBranch').value;
    const year    = document.getElementById('filterYear').value;
    const section = document.getElementById('filterSection').value;
    const status  = document.getElementById('filterStatus').value;

    const filtered = Object.values(allStudents).filter(student => {
        const matchSearch  = !search ||
            student.naam.toLowerCase().includes(search) ||
            student.enrollment.toLowerCase().includes(search);
        const matchBranch  = !branch  || student.branch  === branch;
        const matchYear    = !year    || student.year    === year;
        const matchSection = !section || student.section === section;
        const matchStatus  = !status  ||
            getStatus(student.enrollment,
                todayRecords[student.enrollment]?.time) === status;

        return matchSearch && matchBranch && matchYear &&
               matchSection && matchStatus;
    });

    renderTable(filtered);
}

// Manual entry
function showManualEntry() {
    document.getElementById('modalOverlay').style.display = 'flex';
    document.getElementById('manualEnrollment').focus();
}

function hideManualEntry() {
    document.getElementById('modalOverlay').style.display = 'none';
    document.getElementById('manualEnrollment').value = '';
    document.getElementById('manualError').textContent = '';
}

async function submitManualEntry() {
    const enrollment = document.getElementById('manualEnrollment')
                        .value.trim();
    const errorEl    = document.getElementById('manualError');

    if (!enrollment) {
        errorEl.textContent = 'Enrollment No dalein!';
        return;
    }

    if (!allStudents[enrollment]) {
        errorEl.textContent = 'Yeh student registered nahi hai!';
        return;
    }

    await manualMark(enrollment);
    hideManualEntry();
}

async function manualMark(enrollment) {
    try {
        const response = await fetch('/manual-attendance', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enrollment })
        });

        const result = await response.json();

        if (result.success) {
            // Local record update karo
            todayRecords[enrollment] = {
                enrollment,
                time: result.time,
                ...allStudents[enrollment]
            };
            renderTable();
            updateStats();
        } else {
            alert(result.message);
        }
    } catch (err) {
        alert('Server se connect nahi hua!');
    }
}

function exportCSV() {
    window.open('/export-csv', '_blank');
}