// Tap a video card to play it right there instead of navigating to a new
// page — one less step for a kid who can't read a URL bar to get lost in.
(function () {
    function play(card) {
        const videoId = card.dataset.videoId;
        const media = card.querySelector('.video-media');
        if (!videoId || !media || card.classList.contains('playing')) return;

        const iframe = document.createElement('iframe');
        iframe.src = 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(videoId) + '?autoplay=1';
        iframe.allow = 'autoplay; encrypted-media; fullscreen';
        iframe.allowFullscreen = true;
        iframe.frameBorder = '0';
        media.appendChild(iframe);
        card.classList.add('playing');

        fetch('/api/watched/' + encodeURIComponent(videoId), { method: 'POST' }).catch(function () {});
    }

    function close(card) {
        const media = card.querySelector('.video-media');
        const iframe = media && media.querySelector('iframe');
        if (iframe) iframe.remove();
        card.classList.remove('playing');
    }

    document.addEventListener('click', function (e) {
        const closeBtn = e.target.closest('.video-close-btn');
        if (closeBtn) {
            e.preventDefault();
            close(closeBtn.closest('.video-card'));
            return;
        }

        const card = e.target.closest('.video-card[data-video-id]');
        if (card) {
            e.preventDefault();
            play(card);
        }
    });
})();
