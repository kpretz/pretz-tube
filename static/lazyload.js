// Lazy-load all images with data-src using IntersectionObserver
(function () {
    const imgs = document.querySelectorAll('img.lazy-img[data-src]');

    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    const img = entry.target;
                    img.src = img.dataset.src;
                    img.addEventListener('load', function () {
                        img.classList.add('loaded');
                    });
                    observer.unobserve(img);
                }
            });
        }, { rootMargin: '200px' });  // start loading 200px before visible

        imgs.forEach(function (img) { observer.observe(img); });
    } else {
        // Fallback for older browsers
        imgs.forEach(function (img) {
            img.src = img.dataset.src;
        });
    }
})();
