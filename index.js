const speedCanvas = document.getElementById('speed');
const speedCtx = speedCanvas.getContext('2d');
const speedScaleCanvas = document.getElementById('speedScale');
const speedScaleCtx = speedScaleCanvas.getContext('2d');
const directionCanvas = document.getElementById('direction');
const directionCtx = directionCanvas.getContext('2d');
const directionScaleCanvas = document.getElementById('directionScale');
const directionScaleCtx = directionScaleCanvas.getContext('2d');

function drawSpeedScale() {
    speedScaleCtx.fillStyle = 'rgb(0, 0, 0)';
    speedScaleCtx.font = '12px sans-serif';
    speedScaleCtx.textBaseline = 'middle';

    const interval = 50;
    let label = -150;
    for (let y = 470; y >= 20; y -= 1.5 * interval) {
        speedScaleCtx.fillRect(0, y, 10, 1);
        speedScaleCtx.fillText(String(label), 14, y);
        label += interval;
    }
}

function drawDirectionScale() {
    directionScaleCtx.fillStyle = 'rgb(0, 0, 0)';
    directionScaleCtx.font = '12px sans-serif';
    directionScaleCtx.textBaseline = 'middle';
    directionScaleCtx.textAlign = 'center';

    const interval = 10;
    let label = -30;
    for (let x = 20; x <= 500; x += 8 * interval) {
        directionScaleCtx.fillRect(x, 0, 1, 10);
        directionScaleCtx.fillText(String(label), x, 14);
        label += interval;
    }
}

function speedInit() {
    speedCtx.clearRect(0, 0, speedCanvas.width, speedCanvas.height);
    speedCtx.fillStyle = 'rgb(0, 255, 255)';
    speedCtx.fillRect(0, speedCanvas.height / 2 - 5, speedCanvas.width, 10);
}

function directionInit() {
    directionCtx.clearRect(0, 0, directionCanvas.width, directionCanvas.height);
    directionCtx.fillStyle = 'rgb(255, 0, 255)';
    directionCtx.fillRect(directionCanvas.width / 2 - 5, 0, 10, directionCanvas.height);
}

drawSpeedScale();
drawDirectionScale();
speedInit();
directionInit();
let speed = 0;
let direction = 0;

speedCanvas.addEventListener('click', (event) => {
    let y = event.offsetY;
    if (y < speedCanvas.height / 2 - 5) {
        speedCtx.clearRect(0, 0, speedCanvas.width, speedCanvas.height);
        speedCtx.fillStyle = 'rgb(0, 255, 0)';
        speedCtx.fillRect(0, y, speedCanvas.width, speedCanvas.height / 2 - y);
    } else if (y >= speedCanvas.height / 2 + 5) {
        speedCtx.clearRect(0, 0, speedCanvas.width, speedCanvas.height);
        speedCtx.fillStyle = 'rgb(255, 127, 0)';
        speedCtx.fillRect(0, speedCanvas.height / 2, speedCanvas.width, y - speedCanvas.height / 2);
    } else {
        speedInit();
        y = speedCanvas.height / 2;
    }

    speed = (speedCanvas.height / 2 - y) / 1.5;
    fetch('http://localhost:8129/control', {
        method: 'POST',
        body: JSON.stringify({ speed: speed, direction: direction })
    });
});

directionCanvas.addEventListener('click', (event) => {
    let x = event.offsetX;
    directionCtx.clearRect(0, 0, directionCanvas.width, directionCanvas.height);
    if (x < directionCanvas.width / 2 - 5) {
        directionCtx.fillStyle = 'rgb(0, 0, 255)';
        directionCtx.fillRect(x, 0, directionCanvas.width / 2 - x, directionCanvas.height);
    } else if (x >= directionCanvas.width / 2 + 5) {
        directionCtx.fillStyle = 'rgb(255, 0, 0)';
        directionCtx.fillRect(directionCanvas.width / 2, 0, x - directionCanvas.width / 2, directionCanvas.height);
    } else {
        directionInit();
        x = directionCanvas.width / 2;
    }

    direction = (x - directionCanvas.width / 2) / 240;
    fetch('http://localhost:8129/control', {
        method: 'POST',
        body: JSON.stringify({ speed: speed, direction: direction })
    });
});

document.getElementById('exitBtn').addEventListener('click', () => {
    fetch('http://localhost:8129/shutdown', {
        method: 'POST'
    }).then(() => {
        window.close();
    });
});