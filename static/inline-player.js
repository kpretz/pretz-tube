// Tap a video card to play it right there instead of navigating to a new
// page — one less step for a kid who can't read a URL bar to get lost in.
//
// Also: only one video plays at a time (starting one pauses the others), and
// the screen is kept awake while something is playing, since some tablets
// (e.g. Fire) dim and lock mid-video.
(function () {
    var YT_ORIGIN = 'https://www.youtube-nocookie.com';
    var PLAYING = 1;
    var ENDED = 0;
    var PAUSED = 2;

    var activeCards = new Set();  // cards currently playing (drives the wake lock)
    var wakeLock = null;
    var wakeLockPending = false;

    function requestWakeLock() {
        if (!('wakeLock' in navigator) || wakeLock || wakeLockPending) return;
        wakeLockPending = true;
        navigator.wakeLock.request('screen').then(function (lock) {
            wakeLockPending = false;
            // Everything stopped while the request was in flight.
            if (!activeCards.size) { lock.release().catch(function () {}); return; }
            wakeLock = lock;
            lock.addEventListener('release', function () { wakeLock = null; });
        }).catch(function () { wakeLockPending = false; });
    }

    function releaseWakeLock() {
        if (!wakeLock) return;
        wakeLock.release().catch(function () {});
        wakeLock = null;
    }

    // The browser drops the lock when the tab is hidden; take it back on return.
    document.addEventListener('visibilitychange', function () {
        if (document.visibilityState === 'visible' && activeCards.size) requestWakeLock();
    });

    function setActive(card, isActive) {
        if (isActive) {
            activeCards.add(card);
            requestWakeLock();
        } else {
            activeCards.delete(card);
            if (!activeCards.size) releaseWakeLock();
        }
    }

    function command(card, func) {
        var iframe = card.querySelector('iframe');
        if (!iframe || !iframe.contentWindow) return;
        iframe.contentWindow.postMessage(
            JSON.stringify({ event: 'command', func: func, args: [] }), YT_ORIGIN);
    }

    function pauseOthers(except) {
        document.querySelectorAll('.video-card.playing').forEach(function (other) {
            if (other === except) return;
            command(other, 'pauseVideo');
            setActive(other, false);
        });
    }

    function play(card) {
        var videoId = card.dataset.videoId;
        var media = card.querySelector('.video-media');
        if (!videoId || !media || card.classList.contains('playing')) return;

        setActive(card, true);
        pauseOthers(card);

        var iframe = document.createElement('iframe');
        iframe.src = YT_ORIGIN + '/embed/' + encodeURIComponent(videoId) + '?autoplay=1&enablejsapi=1';
        iframe.allow = 'autoplay; encrypted-media; fullscreen';
        iframe.allowFullscreen = true;
        iframe.frameBorder = '0';
        // Subscribe to player state changes so resuming a paused card also
        // pauses whatever else is playing.
        iframe.addEventListener('load', function () {
            iframe.contentWindow.postMessage(
                JSON.stringify({ event: 'listening', id: videoId, channel: 'widget' }), YT_ORIGIN);
        });
        media.appendChild(iframe);
        card.classList.add('playing');

        fetch('/api/watched/' + encodeURIComponent(videoId), { method: 'POST' }).catch(function () {});
    }

    function close(card) {
        var media = card.querySelector('.video-media');
        var iframe = media && media.querySelector('iframe');
        if (iframe) iframe.remove();
        card.classList.remove('playing');
        setActive(card, false);
    }

    window.addEventListener('message', function (e) {
        if (e.origin !== YT_ORIGIN) return;

        var data;
        try { data = JSON.parse(e.data); } catch (err) { return; }
        if (data.event !== 'onStateChange') return;

        var card = Array.prototype.find.call(
            document.querySelectorAll('.video-card.playing'),
            function (c) {
                var iframe = c.querySelector('iframe');
                return iframe && iframe.contentWindow === e.source;
            });
        if (!card) return;

        if (data.info === PLAYING) {
            setActive(card, true);
            pauseOthers(card);
        } else if (data.info === PAUSED || data.info === ENDED) {
            setActive(card, false);
        }
    });

    document.addEventListener('click', function (e) {
        var closeBtn = e.target.closest('.video-close-btn');
        if (closeBtn) {
            e.preventDefault();
            close(closeBtn.closest('.video-card'));
            return;
        }

        var card = e.target.closest('.video-card[data-video-id]');
        if (card) {
            e.preventDefault();
            play(card);
        }
    });
})();
